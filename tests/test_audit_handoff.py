"""Synthetic Band text pages only; exercise the public, redacted CLI."""
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
A = "0123456789abcdef0123456789abcdef01234567"
B = "b" * 40
C = "c" * 40
SPEC = "Build a widget.\n\nKeep it blue."
ARGS = ["--dispatch-id", "D", "--lead", "L", "--builder", "B", "--reviewer", "R"]


def cycle(sha=A, verdict="ACCEPT", spec=SPEC, report=None):
    report = report or "Built " + sha
    handoff = spec.replace("\n\n", "\nSPEC\n")
    return [("L", "@[[B]] Implement.\n" + handoff),
            ("B", "@[[L]] " + report),
            ("L", "@[[R]] Review.\n" + spec.replace("\n\n", "\n") + "\n" + report),
            ("R", f"@[[L]] {verdict} {sha}")]


def page(events, spec=SPEC):
    rows = [("U", "@[[L]] " + spec), *events]
    messages = [dict(id=f"m{i}" if i else "D", sender_type="User" if s == "U" else "Agent",
                     sender_id=s, inserted_at=f"2026-12-16T00:00:{i+1:02d}Z", content=text)
                for i, (s, text) in enumerate(rows)]
    return dict(has_more=False, page=1, total_pages=0, next_cursor=None, messages=messages)


class HandoffTest(unittest.TestCase):
    def check(self, data, status="pass", rounds=1, reason=None, args=ARGS):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        result = subprocess.run([sys.executable, "-m", "scripts.audit_handoff", *args],
                                input=raw, cwd=ROOT, capture_output=True, timeout=15)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.returncode, {"pass": 0, "fail": 1, "review": 2}[status])
        self.assertEqual(json.loads(result.stdout), dict(status=status, rounds=rounds,
                                                         reasons=[reason] if reason else []))

    def test_example_and_reverse_page(self):
        data = page(cycle())
        self.check(data)
        data["messages"].reverse()
        data["messages"][0]["irrelevant"] = {"extra": 42}
        self.check(dict(data, total_pages=1))

    def test_stage_isolation(self):
        data = page(cycle(A, "REJECT") + [("U", "@[[L]] " + SPEC)] + cycle(B))
        self.check(data, "fail", 1, "rejected")
        self.check(data, args=["--dispatch-id", "m5", *ARGS[2:]])
        self.check(page(cycle()[:3] + [("U", "@[[L]] other"), cycle()[-1]]),
                   "fail", 0, "missing_verdict")

    def test_incomplete_page(self):
        for meta in (dict(has_more=True), dict(has_more=0), dict(page=2), dict(page=True),
                     dict(total_pages=2), dict(next_cursor="PRIVATE")):
            with self.subTest(meta=meta):
                self.check(dict(page(cycle()), **meta), "review", 0, "incomplete_page")

    def test_invalid_identity_and_time(self):
        self.check(page(cycle()), "review", 0, "invalid_seats", ARGS[:-1] + ["B"])
        self.check(page(cycle()), "review", 0, "invalid_dispatch", ["--dispatch-id", "m1", *ARGS[2:]])
        for pos, fields, reason in (
                (1, {"id": "D"}, "duplicate_id"),
                (3, {"id": "m1"}, "duplicate_id"),
                (1, {"sender_id": 4}, "invalid_message"),
                (1, {"inserted_at": "yesterday"}, "invalid_message"),
                (1, {"inserted_at": "2026-12-16T00:00:01Z"}, "invalid_dispatch"),
                (4, {"inserted_at": "2026-12-16T01:00:04+01:00"}, "ambiguous_order")):
            data = page(cycle())
            data["messages"][pos].update(fields)
            self.check(data, "review", 0, reason)

    def test_quote_is_not_direct_and_display_name_is_not_sender(self):
        for index, reason in ((0, "invalid_dispatch"), (1, "out_of_order"),
                              (2, "out_of_order"), (3, "out_of_order"), (4, "missing_verdict")):
            data = page(cycle())
            data["messages"][index]["content"] = "Example:\n" + data["messages"][index]["content"]
            self.check(data, "fail", 0, reason)
        data = page(cycle())
        data["messages"][-1].update(sender_id="other", display_name="R")
        self.check(data, "fail", 0, "missing_verdict")

    def test_notice_is_not_a_handoff(self):
        notice = ("L", "@[[B]] STATUS: waiting\n" + SPEC)
        self.check(page([notice] + cycle()))
        self.check(page([notice] + cycle()[1:]), "fail", 0, "out_of_order")
        self.check(page(cycle()[:2] + [("L", "@[[R]] FYI\n" + SPEC + "\nBuilt " + A),
                                       cycle()[-1]]), "fail", 0, "out_of_order")

    def test_repeated_spec_order_case_and_whitespace(self):
        spec = "One\nRepeat\nTwo\nRepeat"
        events = cycle(spec=spec)
        events[0] = ("L", "@[[B]] One  \r\n Repeat\r\n\r\nTITLE\r\nTwo\n Repeat ")
        self.check(page(events, spec))
        for i in (0, 2):
            for bad in ("One\nRepeat\nTwo", "One\nRepeat\nRepeat\nTwo", spec.lower()):
                events = cycle(spec=spec)
                events[i] = ("L", events[i][1].replace(spec, bad))
                self.check(page(events, spec), "fail", 0, "missing_spec_line")

    def test_no_double_spending_spec_lines_for_report(self):
        report = "Keep it blue.\nBuilt " + A
        events = cycle(report=report)
        self.check(page(events))
        events[2] = cycle()[2]
        self.check(page(events), "fail", 0, "missing_report")

    def test_complete_parts_on_both_delegations(self):
        events = [("L", "@[[B]] 1/2 Implement.\nBuild a widget."),
                  ("L", "@[[B]] 2/2 Keep it blue."), cycle()[1],
                  ("L", "@[[R]] [Part 1/2]\n" + SPEC),
                  ("L", "@[[R]] [Part 2/2]\nBuilt " + A), cycle()[-1]]
        self.check(page(events))

    def test_bad_parts_need_review_even_if_first_contains_everything(self):
        one = ("L", "@[[B]] (1/2) " + SPEC)
        two = ("L", "@[[B]] (2/2) End.")
        for parts in ([one], [two, one], [one, one, two], [one, two, two],
                      [one, ("L", "@[[R]] (2/2) End.")],
                      [one, ("X", "@[[B]] (2/2) End.")],
                      [one, ("B", "@[[L]] Received."), two],
                      [one, ("L", "@[[B]] (2/3) End.")]):
            self.check(page(parts + cycle()[1:]), "review", 0, "ambiguous_parts")

    def test_wrong_revision_and_non_hash(self):
        for index in (2, 3):
            events = cycle()
            events[index] = cycle(B)[index]
            self.check(page(events), "fail", 0, "revision_mismatch")
        for invalid in (A[:12], A + "a", "x" + A):
            self.check(page(cycle(invalid)), "fail", 0, "out_of_order")

    def test_verdict_must_follow_submission_and_review_request(self):
        assign, report, review, verdict = cycle()
        for wrong in ([assign, verdict, report, review], [assign, review, report, verdict],
                      [assign, report, verdict, review]):
            self.check(page(wrong), "fail", 0, "out_of_order")
        for bad in ("NOT ACCEPT ", "ACCEPT or REJECT ", "ACCEPT? ", "ACCEPT pending "):
            self.check(page(cycle()[:-1] + [("R", "@[[L]] " + bad + A)]),
                       "review", 0, "ambiguous_verdict")

    def test_rejection_requires_fresh_handoff_revision_and_verdict(self):
        rejected = cycle(A, "REJECT")
        self.check(page(rejected + cycle(B)), rounds=2)
        self.check(page(rejected + cycle()), "fail", 1, "revision_mismatch")
        self.check(page(rejected + cycle(B)[1:]), "fail", 1, "out_of_order")
        self.check(page(cycle() + cycle(B)[:-1]), "fail", 1, "missing_verdict")
        self.check(page(rejected + cycle(B)[:-1] + [cycle()[-1]]), "fail", 1, "revision_mismatch")

    def test_duplicate_summary_cannot_replace_the_full_report(self):
        events = cycle(report="Built " + A + "\nchecks 8/8\nno gaps")
        echo = ("B", "@[[L]] Built " + A)
        self.check(page(events[:2] + [echo] + events[2:] + [echo]))
        self.check(page(events[:2] + [echo] + cycle()[2:]), "fail", 0, "missing_report")

    def test_contradictory_verdict_and_misplaced_parts(self):
        events = cycle()
        self.check(page(events + [events[-1]]))
        for suffix, reason in (("\nREJECT " + A, "ambiguous_verdict"),
                               ("\nPart 1/2", "ambiguous_parts")):
            self.check(page(events[:-1] + [("R", events[-1][1] + suffix)]), "review", 0, reason)

    def test_negative_handoffs_and_work_in_progress_are_not_evidence(self):
        data = page(cycle())
        data["messages"][1]["content"] = "@[[B]] Do not implement.\n" + SPEC
        self.check(data, "review", 0, "ambiguous_handoff")
        self.check(page(cycle(report="Still working, base " + A)), "fail", 0, "out_of_order")
        self.check(page(cycle(report="Built " + A + ", checks 8/8")))
        self.check(page([("B", " ")] + cycle()), "review", 0, "invalid_message")

    def test_ambiguous_review_and_report_versions(self):
        for suffix, reason in ((" " + B[:9] + "\nBase " + A, "ambiguous_revision"),
                               ("\nExample: Built " + A, "ambiguous_verdict")):
            self.check(page(cycle()[:-1] + [("R", "@[[L]] ACCEPT" + suffix)]),
                       "review", 0, reason)
        self.check(page(cycle(report="Built " + B[:10] + "\nBase " + A)),
                   "review", 0, "ambiguous_revision")
        extra = ("B", "@[[L]] Built " + A + "\nAdditional evidence")
        self.check(page(cycle()[:2] + [extra] + cycle()[2:]), "review", 0, "ambiguous_report")

    def test_conflicting_summaries_need_review(self):
        for who, msg, reason in (("B", "Summary: Built " + B, "ambiguous_revision"),
                                 ("R", "Summary: REJECT " + A, "ambiguous_verdict"),
                                 ("R", "REJECTED " + A, "ambiguous_verdict")):
            self.check(page(cycle() + [(who, "@[[L]] " + msg)]), "review", 1, reason)
        self.check(page(cycle() + [("R", "@[[L]] Summary: ACCEPT " + A)]))

    def test_numbered_sections_are_not_multipart(self):
        events = cycle()
        headings = "PART 1 — VERIFIED BASELINE\n(0 of 2 repairs)\nsee PART 6\n"
        assign = ("L", "@[[B]] " + headings + "PART 2 — ORIGINAL DISPATCHER TASK\n" + SPEC)
        review = ("L", "@[[R]] " + headings + "PART 2 — ORIGINAL DISPATCHER TASK\n"
                  + SPEC + "\nPART 3 — IMPLEMENTATION REPORT\nBuilt " + A)
        self.check(page([assign, events[1], review, events[3]]))
        self.check(page([assign, events[1], ("L", review[1].replace("\nBuilt " + A, "")),
                         events[3]]), "fail", 0, "missing_report")
        # Headings inside real fragments are still included as body lines.
        split = [("L", "@[[B]] Part 1/2\n" + headings + "Build a widget."),
                 ("L", "@[[B]] Part 2/2\nPART 2 — TASK\nKeep it blue.")]
        self.check(page(split + events[1:]))
        for bad in (split[:1], split[::-1], [split[0], ("L", assign[1])],
                    [("L", assign[1] + "\n[Part 2/3]")],
                    [("L", assign[1] + "\n(2/3) Another body")],
                    [("L", assign[1] + "\n[Part 2／3]")],
                    [("L", "@[[B]] ## 1/2\n" + SPEC)],
                    [("L", "@[[B]] **[1/2]**\n" + SPEC)]):
            self.check(page(bad + events[1:]), "review", 0, "ambiguous_parts")

    def test_parent_and_current_revisions_bind_independently(self):
        report = ("Completed\n- **Parent commit:** " + B + "\n- **Current commit:** " + A
                  + "\nChecks passed (0 of 2 repairs)")
        events = cycle(report=report)
        summary = ("B", "@[[L]] Summary: Current commit: " + A + "; parent: " + B)
        self.check(page(events[:2] + [summary] + events[2:] + [summary]))
        for altered in (report.replace("Parent commit:", "Unlabeled:"),
                        report.replace("Current commit:", "Parent commit:"),
                        report.replace("Current commit:", "Unlabeled:"),
                        report.replace(A, A[:8]), report.replace("Parent commit:", "Current commit:"),
                        report.replace(B, A), "Parent commit: " + B):
            self.check(page(cycle(report=altered)), "review", 0, "ambiguous_revision")
        for line in ("- **Parent commit:** " + B, "Checks passed (0 of 2 repairs)"):
            revised = ("L", events[2][1].replace("\n" + line, ""))
            self.check(page(events[:2] + [revised, events[3]]), "fail", 0, "missing_report")
        self.check(page(events[:2] + [("B", "@[[L]] Summary: Built " + B)] + events[2:]),
                   "review", 0, "ambiguous_revision")
        for quoted in ("> Built " + A,
                       "Example:\n```\nCurrent commit: " + A + "\nParent commit: " + B + "\n```",
                       "Example:\n~~~text\nBuilt " + A + "\n~~~~"):
            self.check(page(cycle(report=quoted)), "review", 0, "ambiguous_revision")
        parent_accepted = ("R", "@[[L]] ACCEPT " + B)
        self.check(page(events[:-1] + [parent_accepted]), "fail", 0, "revision_mismatch")

    def test_markdown_verdict_has_direct_role_and_exact_version(self):
        header = "REVIEW VERDICT — revision r1: "
        verdict = ("R", "@[[L]] " + header + "**ACCEPT** " + A)
        self.check(page(cycle()[:-1] + [verdict]))
        self.check(page(cycle()[:-1] + [("B", verdict[1])]), "fail", 0, "missing_verdict")
        self.check(page(cycle()[:-1] + [("R", verdict[1].replace(A, B))]),
                   "fail", 0, "revision_mismatch")
        self.check(page(cycle()[:-1] + [("R", verdict[1].replace(A, B[:8]) + "\nBase " + A)]),
                   "review", 0, "ambiguous_revision")
        for bad in ("Example: " + header + "**ACCEPT** " + A, header + "**ACCEPT**? " + A,
                    header + "**ACCEPT** " + A + " (provisional only)",
                    header + "**ACCEPT** " + A + "\n" + header + "**REJECT** " + A):
            self.check(page(cycle()[:-1] + [("R", "@[[L]] " + bad)]),
                       "review", 0, "ambiguous_verdict")
        reject = ("R", verdict[1].replace("ACCEPT", "REJECT"))
        self.check(page(cycle()[:-1] + [reject] + cycle(B)), rounds=2)

    def test_final_report_is_not_a_review_request(self):
        events = cycle()
        final = ("L", "@[[R]] @[[U]] **FINAL ACCEPTED** " + A)
        self.check(page(events + [final]))
        self.check(page(events + [("L", "@[[R]] FINAL ACCEPTED " + A)]))
        self.check(page(events[:2] + [final]), "fail", 0, "missing_review")
        self.check(page(events[:3] + [final]), "fail", 0, "missing_verdict")
        self.check(page(events + [("L", "@[[R]] @[[U]] Review another revision\n" + SPEC)]),
                   "review", 1, "ambiguous_recipient")
        self.check(page(events + [("L", "@[[R]] Example: FINAL ACCEPTED " + A)]),
                   "fail", 1, "out_of_order")

    def test_r2_numbered_commit_with_parent_in_the_same_line(self):
        report = "**1. Commit:** " + A + " (parent " + B + ", history preserved)\nChecks passed."
        self.check(page(cycle(report=report)))
        self.check(page(cycle(report=report.replace("parent " + B, "parent " + B + ", " + C))),
                   "review", 0, "ambiguous_revision")
        self.check(page(cycle(report=report.replace("parent ", "reference "))),
                   "review", 0, "ambiguous_revision")
        self.check(page(cycle(report=report.replace(B, B + "b"))),
                   "review", 0, "ambiguous_revision")
        self.check(page(cycle(report=report.replace(")", ""))),
                   "review", 0, "ambiguous_revision")

    def test_r2_baseline_repeat_and_summary_do_not_replace_primary_report(self):
        report = ("Implementation report\nCOMMIT: " + A + "\nPARENT: " + B
                  + "\n1. Baseline: git rev-parse HEAD -> " + B + "; clean"
                  + "\nChecks passed.\nStopping here.")
        assign, submit, review, verdict = cycle(report=report)
        echo = ("B", "@[[L]] - Commit " + A + " (parent " + B[:9] + "...)")
        self.check(page([assign, submit, echo, review, verdict, echo]))
        self.check(page(cycle(report=report.replace(" -> " + B, " -> " + C))),
                   "review", 0, "ambiguous_revision")
        self.check(page(cycle(report=report.replace("\nPARENT: " + B, ""))),
                   "review", 0, "ambiguous_revision")
        for new_echo in (echo[1].replace(B[:9], C[:9]), echo[1].replace("parent ", ""),
                         echo[1].replace("parent ", "current "),
                         echo[1].replace("parent ", "possibly parent "),
                         echo[1].replace("...)", " or " + C[:9] + "...)"),
                         echo[1].replace(A, A[:9]), echo[1].replace(B[:9], B[:5])):
            self.check(page([assign, submit, ("B", new_echo), review, verdict]),
                       "review", 0, "ambiguous_revision")
        final = ("L", "@[[R]] @[[U]] FINAL ACCEPTED " + A)
        for cut in (("Implementation report\n",), ("\nStopping here.",),
                    ("Implementation report\n", "\nStopping here.")):
            broken = review[1]
            for line in cut:
                broken = broken.replace(line, "")
            self.check(page([assign, submit, echo, ("L", broken), verdict, final]),
                       "fail", 0, "missing_report")
        self.check(page([assign, submit, echo, cycle()[2], verdict]),
                   "fail", 0, "missing_report")

    def test_r2_review_target_and_parent_are_distinct(self):
        events = cycle(report="COMMIT: " + A + "\nPARENT: " + B)
        good = "@[[L]] ACCEPT " + A + "\nParent commit: " + B
        self.check(page(events[:-1] + [("R", good), ("R", good)]))
        self.check(page(events[:-1] + [("R", good.replace("\nParent commit: ", " (parent ") + ")")]))
        for bad in (good.replace(A, B), good.replace(A, C), good.replace(B, C),
                    good.replace("Parent commit:", "Also mentioned:"),
                    good.replace("Parent commit:", "Revision reviewed:"),
                    good.replace("Parent commit: " + B, "Parent: " + A),
                    good.replace(B, B + "b")):
            self.check(page(events[:-1] + [("R", bad)]), "fail", 0, "revision_mismatch")
        self.check(page(events[:-1] + [("R", "@[[L]] ACCEPT\nRevision reviewed: " + A
                                       + "\nParent commit: " + B)]),
                   "review", 0, "ambiguous_verdict")
        self.check(page(events[:-1] + [("R", good + "\nREJECT " + A)]),
                   "review", 0, "ambiguous_verdict")

    def test_r3_receipt_requires_review_in_progress_and_matching_revisions(self):
        report = "Implementation report\nCOMMIT: " + A + "\nPARENT: " + B + "\nChecks passed."
        assign, submit, review, verdict = cycle(report=report)
        notification = (
            "@[[B]] Implementation report for r1 is validated against the repo "
            f"(commit {A} on base {B}) and the same revision has been handed off for "
            "independent review. Awaiting the review verdict before any final decision."
        )
        alternative = (
            "@[[B]] **Progress receipt:** We verified the builder report against the checkout "
            f"(current commit: {A}; parent commit: {B}). We sent the same commit for review;"
            "\nwaiting for the verdict."
        )
        for text in (notification, alternative):
            self.check(page([assign, submit, review, ("L", text), verdict]))
            self.check(page([assign, submit, review, ("L", text),
                             ("R", "@[[L]] ACCEPT\nRevision reviewed: " + A)]),
                       "review", 0, "ambiguous_verdict")
        for label in ("", "Notice: ", "Update: ", "FYI: ", "Summary: ", "Ack: ",
                      "通知：", "Status: FYI: "):
            premature = notification.replace("@[[B]] ", "@[[B]] " + label)
            self.check(page([assign, submit, ("L", premature), review, verdict]),
                       "fail", 0, "out_of_order")
            appended = premature + " Implement a second revision."
            inserted = premature.replace("Implementation report", "Restart. Implementation report")
            self.check(page([assign, submit, ("L", appended), review, verdict]),
                       "review", 0, "ambiguous_receipt")
            if label:
                self.check(page([assign, submit, ("L", inserted), review, verdict]),
                           "review", 0, "ambiguous_receipt")
            else:
                self.check(page([assign, submit, ("L", inserted), review, verdict]),
                           "fail", 0, "out_of_order")
        self.check(page([assign, submit, review, verdict, ("L", notification)]),
                   "fail", 1, "out_of_order")
        self.check(page([assign, submit, review, ("L", notification)]),
                   "fail", 0, "missing_verdict")
        self.check(page([assign, submit, review, ("L", "@[[B]] Status: waiting."), verdict]))
        self.check(page([assign, submit, review, ("L", "@[[B]] Status: waiting.\nRetry."), verdict]),
                   "fail", 0, "out_of_order")

        for wrong in (notification.replace(A, C), notification.replace(B, C),
                      notification.replace("commit " + A, "commit " + B),
                      notification.replace("base " + B, "base " + A)):
            self.check(page([assign, submit, review, ("L", wrong), verdict]),
                       "fail", 0, "revision_mismatch")
        for unclear in (notification + "\nPlease add more tests.",
                        notification.replace(". Awaiting", "; add tests. Awaiting"),
                        notification.replace("has been handed off", "has not been handed off"),
                        notification.replace(A, A[:8]), notification.replace(B, B[:8]),
                        notification.replace("Awaiting the review verdict before any final decision.", "")):
            self.check(page([assign, submit, review, ("L", unclear), verdict]),
                       "review", 0, "ambiguous_receipt")
        self.check(page([assign, submit, review, ("L", "@[[B]] STATUS: Please retry with " + C),
                         verdict]), "fail", 0, "out_of_order")
        self.check(page(cycle()[:-1] + [("L", notification), verdict]),
                   "fail", 0, "revision_mismatch")
        quoted_example = "For the user guide, quote this example:\n" + notification.split(" ", 1)[1]
        self.check(page(cycle(spec=quoted_example), quoted_example))

    def test_r3_abbreviated_baseline_corroborates_only_declared_parent(self):
        proof = "1. Baseline: git rev-parse HEAD -> " + B[:8] + "...; git status --porcelain empty. Exit 0."
        report = "Implementation report\nCOMMIT: " + A + "\nPARENT: " + B + "\n" + proof + "\nStopping."
        self.check(page(cycle(report=report)))
        for wrong in (report.replace(B[:8] + "...", C[:8] + "..."),
                      report.replace("\nPARENT: " + B, ""),
                      report.replace("COMMIT: " + A, "COMMIT: " + A[:8]),
                      report.replace(B[:8] + "...", B[:8] + " or " + C[:8]),
                      report.replace(B[:8] + "...", B[:6] + "...")):
            self.check(page(cycle(report=wrong)), "review", 0, "ambiguous_revision")
        collision = B[:8] + "1" * 32
        self.check(page(cycle(collision, report=report.replace(A, collision))),
                   "review", 0, "ambiguous_revision")
        self.check(page(cycle()[:-1] + [("R", "@[[L]] ACCEPT " + A[:8] + "\nFull result " + A)]),
                   "review", 0, "ambiguous_revision")
        assign, submit, review, verdict = cycle(report=report)
        self.check(page([assign, submit, review, submit, verdict]))
        echo = ("B", "@[[L]] Summary: Commit " + A + " (parent " + B[:8] + "...)")
        for cut in ("Implementation report\n", "\nStopping.", "\n" + proof):
            self.check(page([assign, submit, echo, ("L", review[1].replace(cut, "")), verdict]),
                       "fail", 0, "missing_report")

    def test_redaction_including_usage_and_bad_json(self):
        secret = "PRIVATE-token /path/to/key"
        self.check(page(cycle(report=secret + "\n" + A), secret), "fail", 0, "missing_spec_line")
        self.check(page(cycle()), "review", 0, "invalid_arguments", ARGS + [secret])
        for raw in (b'{"data":"PRIVATE"', b"\xffPRIVATE"):
            self.check(raw, "review", 0, "invalid_input")
        for raw in (b'{"PRIVATE":1,"PRIVATE":2}', b'{"PRIVATE":NaN}'):
            self.check(raw, "review", 0, "invalid_json")


if __name__ == "__main__":
    unittest.main()
