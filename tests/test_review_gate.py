"""Synthetic CLI pages and throwaway local Git history only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = "Task: PRIVATE\nKeep Case.\nKeep Case.\nEnd."
ASSIGN = ("L", "@[[B]] Implement.\n" + SPEC)


def page(*events):
    rows = [("U", "@[[L]] " + SPEC), *events]
    messages = [dict(id=str(i), sender_id=sender, sender_type="User" if sender == "U" else "Agent",
                     inserted_at=f"2026-12-16T00:00:{i:02d}Z", content=text)
                for i, (sender, text) in enumerate(rows)]
    return dict(page=1, has_more=False, total_pages=0, next_cursor=None, messages=messages)


def cycle(sha, parent=None, title="Review.", report=None):
    if report is None:
        report = f"COMMIT: {sha}\n" + (f"PARENT: {parent}\n" if parent else "")
        report += "Checks: 4 passed, exit 0.\nEnd."
    return [ASSIGN, ("B", "@[[L]] " + report), ("L", f"@[[R]] {title}\n{SPEC}\n{report}")]


class GateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.repo = Path(work.name) / "PRIVATE repository"
        cls.repo.mkdir()
        cls.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        cls.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Test", "-c",
                                            "user.email=test@example.invalid", *args],
                                           cwd=cls.repo, env=cls.env, input=b"").decode().strip()

        git("init", "-q")
        cls.tree = git("mktree")
        cls.first = git("commit-tree", cls.tree, "-m", "baseline")
        cls.second = git("commit-tree", cls.tree, "-p", cls.first, "-m", "repair")
        cls.third = git("commit-tree", cls.tree, "-p", cls.second, "-m", "later")
        cls.other = git("commit-tree", cls.tree, "-m", "side")
        cls.tip = git("commit-tree", cls.tree, "-p", cls.third, "-p", cls.other, "-m", "merge")
        git("update-ref", "HEAD", cls.tip)
        cls.stray = git("commit-tree", cls.tree, "-p", cls.first, "-m", "unmerged")
        git("tag", "-a", "test", "-m", "tag", cls.first)
        cls.tag = git("rev-parse", "refs/tags/test")
        # A replacement must not be able to rewrite the recorded direct parent.
        git("replace", cls.third, cls.second)

    def check(self, data, status="pass", reason=None, target="3", repo=None, extra=()):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        args = ["--dispatch-id", "0", "--review-id", target, "--lead", "L", "--builder", "B",
                "--reviewer", "R", "--repo", str(repo or self.repo), *extra]
        result = subprocess.run([sys.executable, "-B", "-m", "scripts.review_gate", *args],
                                input=raw, cwd=ROOT, capture_output=True, timeout=20,
                                env=dict(self.env, GIT_DIR="PRIVATE-not-the-repo"))
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.returncode, {"pass": 0, "fail": 1, "review": 2}[status], result.stdout)
        self.assertEqual(json.loads(result.stdout),
                         dict(status=status, reasons=[reason] if reason else []))

    def test_two_rounds_historical_and_reversed(self):
        for damaged in (False, True):
            data = page(*cycle(self.first), ("R", "@[[L]] REJECT " + self.first),
                        *cycle(self.second, self.first, "Review " + self.second))
            if damaged:
                m = data["messages"][3]
                m["content"] = m["content"].replace("4 passed", "26 passed")
            data["messages"].reverse()
            self.check(data, target="7")
            if damaged:
                self.check(data, "fail", "missing_report")
            else:
                self.check(data)

    def test_future_and_spent_reports(self):
        assignment, report, review = cycle(self.second, self.first)
        for events in ([assignment, review, report], [assignment, report, review, review],
                       [assignment, report, review, report, review],
                       [assignment, report, review, assignment, review],
                       [assignment, report, review, assignment, report, review]):
            target = "2" if events[1] == review else str(len(events))
            self.check(page(*events), "fail", "missing_fresh_report", target)
        self.check(page(assignment, report, assignment, review), "fail", "missing_fresh_report", "4")

    def test_only_declared_docker_filter_is_not_a_revision(self):
        tag = "12345678-abcd-4def-8abc-0123456789ab"
        declaration = f"Use --label ai.darktwins.practice={tag} for manual services."
        command = f"docker ps --filter label=ai.darktwins.practice={tag} --format example"

        def sample(note, declared=declaration):
            report = f"COMMIT: {self.second}\nPARENT: {self.first}\nChecks: {note}"
            data = page(*cycle(self.second, report=report))
            for msg in data["messages"]:
                msg["content"] = msg["content"].replace(SPEC, SPEC + "\n" + declared)
            return data

        self.check(sample(command))
        for note in (command + " deadbee", command + " " + self.first, tag,
                     command.replace("12345678", "abcd1234"), command.replace("ps", "log")):
            self.check(sample(note), "review", "ambiguous_revision")
        self.check(sample(command, "No tag"), "review", "ambiguous_revision")
        self.check(sample(command, declaration + " " + declaration.replace("abcd", "aaaa")),
                   "review", "ambiguous_revision")
        changed = sample(command)
        changed["messages"][-1]["content"] = changed["messages"][-1]["content"].replace(
            "--format example", "--format different")
        self.check(changed, "fail", "missing_report")

    def test_report_provenance(self):
        assignment, report, review = cycle(self.first)
        for fake in (("X", report[1]), ("B", "Example:\n" + report[1]),
                     ("B", report[1].replace("[[L]]", "[[R]]")),
                     ("B", "@[[L]] Summary: " + self.first),
                     ("B", "@[[L]] status\nCOMMIT: " + self.first),
                     ("B", "@[[L]] Example\nCOMMIT: " + self.first + "\nChecks")):
            self.check(page(assignment, fake, review), "fail", "missing_fresh_report")
        summary = ("B", "@[[L]] Summary: " + self.first)
        self.check(page(assignment, report, summary, review), target="4")
        self.check(page(assignment, report, summary, ("L", "@[[R]] Review\n" + SPEC +
                        "\nSummary: " + self.first)), "fail", "missing_report", "4")
        self.check(page(assignment, report, cycle(self.second)[1], review),
                   "review", "ambiguous_report", "4")

        self.check(page(assignment, report, ("B", "@[[L]] Summary: " + self.second), review),
                   "review", "ambiguous_revision", "4")

    def test_assignment_and_review_each_need_all_spec_lines(self):
        for index in (1, 3):
            for replacement in ("", "keep Case.\n"):
                data = page(*cycle(self.first))
                m = data["messages"][index]
                m["content"] = m["content"].replace("Keep Case.\n", replacement, 1)
                self.check(data, "fail", "missing_spec_line")

    def test_exact_report_including_header_parent_and_last_line(self):
        assignment, source, (_, review) = cycle(self.second, self.first, "Review " + self.second)
        for text in (review.replace("4 passed", "8 passed"),
                     review.replace(f"COMMIT: {self.second}\n", ""),
                     review.replace(f"PARENT: {self.first}\n", ""),
                     review.rsplit("\n", 1)[0],  # 'End.' already consumed by task
                     review.replace("4 passed", "4 Passed")):
            self.check(page(assignment, source, ("L", text)), "fail", "missing_report")
        self.check(page(assignment, source, ("L", review.replace("\n", " \r\n  \r\n  ")
                                            .replace("Checks:", "RESULTS\nChecks:"))))

    def test_matching_head_observation_is_still_required_verbatim(self):
        observed = f"- HEAD: `git rev-parse HEAD` printed `{self.second}` — exactly the required revision"
        report = f"COMMIT: {self.second}\nPARENT: {self.first}\n{observed}\nChecks: 4 passed."
        assignment, source, (_, relay) = cycle(self.second, report=report)
        self.check(page(assignment, source, ("L", relay)))
        for replacement in ("", observed.replace("printed", "returned"),
                            observed.replace(self.second, self.first)):
            changed = relay.replace(observed, replacement)
            self.check(page(assignment, source, ("L", changed)), "fail", "missing_report")
        # Even a matching observation is not a primary identity on its own.
        for prefix in ("Example:\n", "> ", ""):
            fake = ("B", "@[[L]] " + prefix + observed + "\nChecks: 4 passed.")
            self.check(page(assignment, fake, ("L", relay)), "fail", "missing_fresh_report")

    def test_complete_head_observation_and_review_instructions(self):
        observed = (f"- HEAD: `git rev-parse HEAD` printed `{self.second}` "
                    "— exactly the required revision; repository state untouched.")
        report = f"COMMIT: {self.second}\n{observed}\nChecks: 44 passed."
        assignment, source, (_, relay) = cycle(self.second, report=report)
        relay += (f"\nRevision under review: {self.second} — first confirm yourself "
                  "that it is the clean HEAD before probing."
                  f"\nReport a verdict for revision {self.second}, the full 40-character "
                  "HEAD commit ID you verified, and results.")
        self.check(page(assignment, source, ("L", relay)))
        self.check(page(assignment, source, ("L", relay.replace("; repository state untouched", ""))),
                   "fail", "missing_report")
        for value in (self.first, self.second[:8]):
            changed = report.replace(f"`{self.second}`", f"`{value}`")
            self.check(page(*cycle(self.second, report=changed)), "review", "ambiguous_revision")

    def test_head_guidance_cannot_replace_or_override_target(self):
        check = "confirm that it is the clean HEAD"
        target = f"Review {self.second}. "
        for title in ("Review " + check, target + "\n" + check, target + check + "^",
                      target + check + "; review HEAD", target + check + "; review refs/main",
                      target + "HEAD then " + check, target + check + "; revision: HEAD"):
            self.check(page(*cycle(self.second, title=title)), "review", "ambiguous_revision")
        self.check(page(*cycle(self.second, title=target + check + "; review " + self.first)),
                   "fail", "revision_mismatch")

    def test_head_observation_never_supplies_an_alternative_identity(self):
        observed = f"- HEAD: `git rev-parse HEAD` printed `{self.second}` — exactly the required revision"
        for body in (observed.replace(self.second, self.first),
                     observed.replace(self.second, self.second[:9]),
                     observed + "\n" + observed, observed + f"\nCOMMIT: {self.second}",
                     observed + f"\nPARENT: {self.first}", "> " + observed,
                     f"Different revision __{self.first}__ in prose",
                     "```\n" + observed + "\n```", f"Short revision: `{self.second[:9]}`"):
            report = f"COMMIT: {self.second}\nChecks: 4 passed.\n{body}"
            self.check(page(*cycle(self.second, report=report)), "review", "ambiguous_revision")

    def test_verdict_guidance_requires_an_earlier_explicit_target(self):
        target = f"Review the implementation at revision {self.second}."
        guidance = "Return a verdict tied to this exact revision: REJECT with a minimal reproduction."
        for sep in (" ", "\n"):
            self.check(page(*cycle(self.second, title=target + sep + guidance)))
        for title in ("Review revision: REJECT", "Review " + guidance,
                      "Review " + guidance + " " + target, target + " revision: REJECT",
                      target + " revision: invalid", target + " revision: HEAD",
                      target + " revision: refs/heads/main", target + " revision: " + self.second[:9],
                      target + " " + guidance + " SHA: HEAD"):
            self.check(page(*cycle(self.second, title=title)), "review", "ambiguous_revision")
        for suffix in ("^", "~1", ":path", "@{1}", "..HEAD"):
            self.check(page(*cycle(self.second, title=f"Review revision: {self.second}{suffix}")),
                       "review", "ambiguous_revision")
        self.check(page(*cycle(self.second, title=target + " " + guidance + " Review " + self.first)),
                   "fail", "revision_mismatch")

    def test_report_fidelity_before_review_title_diagnostics(self):
        title = (f"Review at revision {self.second}. Return a verdict tied to this exact "
                 "revision: REJECT with a minimal reproduction.")
        withdrawn = f"Review at revision {self.second}. Withdrawn: {self.first}."
        for heading, old, new in ((title, 4, 26), (withdrawn, 9, 8), ("Review HEAD", 4, 26)):
            report = f"COMMIT: {self.second}\nChecks: {old} passed."
            assignment, source, (_, relay) = cycle(self.second, title=heading, report=report)
            altered = ("L", relay.replace(f"{old} passed", f"{new} passed"))
            self.check(page(assignment, source, altered), "fail", "missing_report")
            self.check(page(assignment, source, altered, ("L", relay)),
                       "fail", "missing_fresh_report", target="4")
        self.check(page(*cycle(self.second, title=withdrawn)), "fail", "revision_mismatch")

    def test_target_revision_is_not_the_parent(self):
        self.check(page(*cycle(self.second, self.first, "Review commit " + self.first)),
                   "fail", "revision_mismatch")
        self.check(page(*cycle(self.second, self.first, "Review " + self.second[:8])),
                   "review", "ambiguous_revision")

        self.check(page(*cycle(self.second, self.first, "Review COMMIT: " + self.second)))
        for title in (f"Review __{self.first}__", f"Review: 提交{self.first}版本"):
            self.check(page(*cycle(self.second, self.first, title)), "fail", "revision_mismatch")

    def test_unclear_review_title(self):
        for title in ("Review HEAD", "Review commit: HEAD", "Review refs/heads/main",
                      "Review " + self.first + "0", "Review " + self.first[:-1] + "x"):
            self.check(page(*cycle(self.first, title=title)), "review", "ambiguous_revision")
        self.check(page(*cycle(self.first, title="Example:\nReview.")), "review", "ambiguous_handoff")

    def test_history_and_object_types(self):
        for sha, parent, reason in (("f" * 40, None, "missing_commit"),
                                    (self.stray, self.first, "not_ancestor"),
                                    (self.tree, None, "not_commit"), (self.tag, None, "not_commit"),
                                    (self.third, self.first, "parent_mismatch"),
                                    (self.second, self.second, "parent_mismatch")):
            self.check(page(*cycle(sha, parent)), "fail", reason)
        self.check(page(*cycle(self.third, self.second)))
        self.check(page(*cycle(self.tip, self.other)))
        self.check(page(*cycle(self.second.upper(), self.first.upper())))

    def test_dispatch_window_and_mentions(self):
        self.check(page(*cycle(self.first), ("U", "@[[L]] other"), *cycle(self.second)),
                   "fail", "invalid_review", "7")
        for index, fields, reason in ((3, dict(sender_id="B"), "invalid_review"),
                                      (3, dict(content="quote @[[R]] Review"), "invalid_review"),
                                      (0, dict(sender_id="B"), "invalid_dispatch"),
                                      (0, dict(content="@[[B]] other"), "invalid_dispatch")):
            data = page(*cycle(self.first))
            data["messages"][index].update(fields)
            self.check(data, "fail", reason)

    def test_fragments_ambiguous_or_incomplete_data(self):
        for i in range(4):
            data = page(*cycle(self.first))
            m = data["messages"][i]
            m["content"] = m["content"].replace("]] ", "]] [1/2] ", 1)
            self.check(data, "review", "ambiguous_parts")
        data = page(*cycle(self.first))
        self.check(dict(data, has_more=True), "review", "incomplete_page")
        self.check(dict(data, next_cursor="PRIVATE"), "review", "incomplete_page")
        data["messages"][3]["inserted_at"] = data["messages"][2]["inserted_at"]
        self.check(data, "review", "ambiguous_order")
        data["messages"][3]["id"] = "2"
        self.check(data, "review", "duplicate_id")

    def test_partial_clone_is_not_a_complete_offline_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.check_call(["git", "init", "-q"], cwd=tmp, env=self.env)
            subprocess.check_call(["git", "config", "remote.origin.promisor", "true"],
                                  cwd=tmp, env=self.env)
            self.check(page(*cycle(self.first)), "review", "incomplete_repository", repo=tmp)

    def test_format_infrastructure_and_redaction(self):
        data = page(*cycle(self.first))
        self.check(data, "review", "git_unavailable", repo=self.repo.parent / "PRIVATE-missing")
        self.check(data, "review", "invalid_arguments", extra=["--repo", "PRIVATE"])
        self.check(b'{"PRIVATE":1,"PRIVATE":2}', "review", "invalid_json")
        self.check(b"PRIVATE", "review", "invalid_input")
        for invalid in ("HEAD", "--help", self.first[:8], self.first + "; echo PRIVATE"):
            self.check(page(*cycle(invalid)), "review", "ambiguous_revision")
            self.check(page(*cycle(self.second, invalid)), "review", "ambiguous_revision")


if __name__ == "__main__":
    unittest.main()
