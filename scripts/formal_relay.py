"""One human dispatch per stage. No application edits, retries of sends or publication."""
import argparse
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from uuid import UUID

from . import audit_handoff as audit, turn_guard
from .practice_relay import freeze, require
from .practice_timing import turns

MINUTES = (210, 265, 265, 270)
SECOND_CAPS = (65, 70, 80, 85)
EXTENDED_CAPS = (180, 225, 240, 255)


def budget(args, n):
    cutoff = getattr(args, "extended_until", None)
    caps = EXTENDED_CAPS
    if cutoff is None:
        cutoff = getattr(args, "second_until", None)
        caps = SECOND_CAPS
    if cutoff is None:
        return MINUTES[n-1]
    remaining = int((cutoff - time.time()) // 60) - 5
    require(remaining >= 25, "insufficient time for another stage")
    return min(remaining, caps[n-1])


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], timeout=15, text=True)


def revisions(repo, base, n):
    require(not git(repo, "rev-parse", "--show-prefix").strip()
            and git(repo, "symbolic-ref", "--short", "HEAD").strip() == "main"
            and not git(repo, "remote") and not git(repo, "status", "--porcelain",
                                                     "--untracked-files=all", "--ignored"),
            "unexpected checkout")
    require((base is None) == (n == 1), "wrong baseline")
    head = git(repo, "rev-parse", "HEAD").strip()
    history = git(repo, "rev-list", "--parents", "--reverse", f"{base}..{head}" if base else head)
    chain = []
    previous = base
    for row in history.splitlines():
        commit, *parents = row.split()
        require(parents == ([previous] if previous else []), "nonlinear history")
        changed = git(repo, "diff-tree", "--root", "--no-commit-id", "-r", "--no-renames",
                      "--name-only", "-z", commit).rstrip("\0").split("\0")
        require(all(p.startswith(f"stage-{n}/") for p in changed), "scope changed")
        chain.append(commit)
        previous = commit
    require(chain and chain[-1] == head, "no new revision")
    for name in ("Dockerfile", "RUN.md"):
        require(git(repo, "cat-file", "-t", f"{head}:stage-{n}/{name}").strip() == "blob",
                "missing deliverable")
    return chain


def history(room):
    # Retry read-only snapshots from the beginning. Never retry a send.
    for attempt in range(3):
        try:
            return read_history(room)
        except (OSError, subprocess.SubprocessError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def read_history(room):
    messages, seen = [], set()
    cursor = None
    for _ in range(50):
        page = json.loads(turn_guard.jam("room", "messages", room, "--type", "text", "--json",
                                        *(["--cursor", cursor] if cursor else [])),
                          object_pairs_hook=audit.unique)
        for m in page["messages"]:
            require(m["chat_id"] == room and m["id"] not in seen, "wrong or duplicate event")
            seen.add(m["id"])
            messages.append({k: m[k] for k in ("id", "inserted_at", "sender_id",
                                                "sender_type", "content")})
        cursor = page.get("next_cursor")
        if page["has_more"] is False:
            require(not cursor, "ambiguous page")
            return sorted(messages, key=audit.timestamp)
        require(isinstance(cursor, str) and cursor, "missing cursor")
    raise ValueError("too many pages")


def evidence(checks, n, role, head, start, end):
    lower, upper = audit.timestamp(start).timestamp() - 5, audit.timestamp(end).timestamp() + 5
    for file in checks.glob(f"s{n}-{role}-*/report.json"):
        require(file.resolve() == file and file.stat().st_size < 4_000_000, "unsafe report")
        report = json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=audit.unique)
        if report.get("revision") != head or report.get("state") != "completed":
            continue
        a, b = (datetime.fromisoformat(report[k].replace("Z", "+00:00")).timestamp()
                for k in ("started_at", "finished_at"))
        if (lower <= a <= b <= upper and report.get("mode") == "isolated"
                and report.get("track") == "exposure" and report.get("claimed_stage") == str(n)
                and report.get("highest_contiguous") == n
                and all(report["stages"].get(str(i)) == "pass" for i in range(1, n + 1))):
            return
    raise ValueError("missing independent evidence")


def verify(args, stage, task, base, n):
    lead, builder, reviewer = args.ids
    chain = revisions(args.repo, base, n)
    rounds, extra = divmod(len(stage) - 2, 4)
    require(not extra and 1 <= rounds <= len(chain), "unmatched turns")
    require(all(audit.timestamp(a) < audit.timestamp(b) for a, b in zip(stage, stage[1:])),
            "ambiguous order")

    def body(msg, sender, recipient):
        to, text = audit.direct(msg)
        require(msg["sender_id"] == sender and to == [recipient] and
                msg["sender_type"] == ("User" if sender == args.human else "Agent"),
                "wrong route")
        return text

    require(body(stage[0], args.human, lead) == task, "unexpected dispatch")
    delegation = "Implement\n" + task
    # Each reported snapshot closes a nonempty range of the scope-checked chain.
    positions = {sha: pos for pos, sha in enumerate(chain)}
    previous = -1
    for i in range(1, len(stage) - 1, 4):
        assign, report, review, verdict = stage[i:i+4]
        require(body(assign, lead, builder) == delegation, "implementation handoff")
        result = body(report, builder, lead)
        lines = result.splitlines()
        require(lines and lines[0].startswith("COMMIT: "), "missing commit")
        rev = lines[0].removeprefix("COMMIT: ")
        pos = positions.get(rev, -1)
        require(pos > previous, "unknown or non-advancing snapshot")
        parent = chain[pos - 1] if pos else base
        if parent:
            require(lines[1:2] == ["PARENT: " + parent], "wrong parent")
        require(not any(line.lstrip().startswith(("COMMIT:", "PARENT:"))
                        for line in lines[2 if parent else 1:]), "unexpected revision header")
        request = body(review, lead, reviewer)
        require(request.startswith("Review " + rev + "\n") and
                request.endswith("\n" + task + "\n" + result), "review handoff")
        decision = body(verdict, reviewer, lead)
        expected = "ACCEPT " if rev == chain[-1] else "REJECT "
        require(decision.splitlines()[0] == expected + rev, "wrong verdict")
        delegation = "Implement\n" + task + "\n" + decision
        previous = pos
    head = chain[-1]
    require(previous == len(chain) - 1, "unreviewed commits after last report")
    require(body(stage[-1], lead, args.human).splitlines()[0] == "FINAL ACCEPTED " + head,
            "wrong final")
    evidence(args.checks, n, "impl", head, assign, report)
    evidence(args.checks, n, "review", head, review, verdict)
    return head


def assignment(args, n, base):
    start = ("Start in this empty Git repository." if n == 1 else
             f"Copy stage-{n-1}/ from frozen HEAD {base} to stage-{n}/ and extend the copy. "
             "Make only the copy writable.")
    minutes = getattr(args, "stage_budget", None) or budget(args, n)
    task = f"""Exposure stage {n} only. Budget: {minutes} minutes from this dispatch.
Shared result repository: {args.repo}
{start} Deliver stage-{n}/ as a complete standalone service with Dockerfile,
source and RUN.md. Commit only stage-{n}/ on main. No pushes or history edits.
Use the cumulative requirements below. Build to the specification, not tests.
No future material, earlier rooms, saved memory, external instructions, agents,
approvals, credentials or test source. No runtime outbound network. Standard
build dependencies allowed. Keep private information out of all tool output.
Measure decision quality against the starting policy on varied examples where
applicable. Aim for a maintainable, presentation-ready, responsive result.
Coordinator: ensure both assigned seats are present before delegating to
{args.peers[1]}. Require independent review by {args.peers[2]}
on each reported clean snapshot including repairs. Each report covers all
commits since the prior report or stage baseline. Give the actual immediate
Git parent of HEAD unless HEAD is the root commit. Review the entire snapshot,
not just the last diff. Use direct Band mentions;
paste this entire dispatch including all specifications verbatim into every
delegation, plus the relevant report or rejection. No human questions, progress
messages or approvals. Send the original User one direct FINAL ACCEPTED <full SHA>
or FINAL BLOCKED with reasons. Allow time for repair and independent recheck.
Run one heavy check at a time. For manual disposable test services only, use
--label ai.darktwins.practice={args.tag} --cpus=2 --memory=3g
and local-only networking. Never embed this operational tag in deliverables.
Normally one service, at most two. Check free space and memory. Clean up only
your own services via traps or finally, including before running the harness.
Keep all scratch, caches and ignored artifacts outside the repo. Do not
modify the harness. Implementer and
Reviewer each independently run this on the clean commit from {args.kit}:
.venv/bin/python -B -m harness run --track exposure --repo {args.repo} --stage {n} --mode isolated --out {args.checks}/s{n}-ROLE-UNIQUE
Replace ROLE with impl or review respectively and UNIQUE with a fresh suffix.
Keep reports. Check claimed stage and highest contiguous both equal {n}.
Report commands, observations, independent probes, risks and gaps honestly.
"""
    extended = getattr(args, "extended_until", None) is not None
    if extended or getattr(args, "second_until", None) is not None:
        task += f"""Evaluation tools: the participant guide explicitly permits the public
simulator challenges/exposure/test/world_{n}.py and its earlier dependencies
from the pinned kit for this stage. This is the sole exception to the ban
on reading test source. No later material, test cases or hidden data.
Use the simulator externally, never in the service. Verify realistic decision
quality and contract compliance over complete default-scale scenarios.
Implementer and reviewer must each exercise make_quarter with independent
fresh seeds, World(..., Http(url), {n}).play() and audit on the candidate,
under the specified limits with default timeouts. Include contrasting profiles
where available. Record profile, seed, completion, loss and peak latency.
Cover sustained and concurrent workloads independently. Measure before
claiming success. Treat a confirmed contract failure as a rejection, not a
passing run. Do not tune to individual examples. Keep probes outside the
repository. Preserve time for repairs and the final handoff.
"""
    if extended:
        task += """The budget is a ceiling for the entire stage, including all reviews
and repairs, not a target. Hand off promptly once evidence is ready.
Implementer and Reviewer: independently check cases at specified limits;
vary data diversity and contention, measure individual request latency
as well as correctness under load. Keep short reproducible probes for
regressions. Distinguish a test setup error from a product failure.
When a UI is required, validate real workflows including error recovery
and readability at narrow and wide widths. Report concise measurements,
not raw logs. Use only this run's scratch space, never prior artifacts.
"""
    return (task + "\n\n".join(git(args.kit, "show",
                                    f"{args.kit_revision}:challenges/exposure/spec/stage-{i}.md")
                                for i in range(1, n+1))).strip()


def ready(args, previous, base, n):
    for unit in (args.guard, args.containers):
        subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit],
                       check=True, timeout=10)
    for peer in args.peers:
        turn_guard.binding(turn_guard.jam("sessions", "--as", peer), args.room)
    require(shutil.disk_usage(args.repo).free >= 2 * 1024**3, "low space")
    require(git(args.kit, "rev-parse", "HEAD").strip() == args.kit_revision
            and not git(args.kit, "status", "--porcelain"), "kit changed")
    require(not os.path.lexists(args.repo / f"stage-{n}") and not git(args.repo, "remote"),
            "unexpected target")
    if base:
        require(git(args.repo, "rev-parse", "HEAD").strip() == base and
                not git(args.repo, "status", "--porcelain", "--ignored"), "base changed")
    else:
        require(not git(args.repo, "rev-list", "--all") and
                {p.name for p in args.repo.iterdir()} == {".git"}, "not empty")
    require(history(args.room) == previous, "history changed")


def dispatch(args, previous, base, n):
    ready(args, previous, base, n)
    marker = args.checks / f"s{n}.attempt"
    marker.touch(mode=0o600, exist_ok=False)
    task = assignment(args, n, base)
    require(len(task.encode()) < 110000, "oversize")
    ready(args, previous, base, n)
    print(f"S{n} dispatch attempt", flush=True)
    try:
        turn_guard.jam("room", "send", args.room, task, "--mention", args.ids[0])
    except (OSError, subprocess.SubprocessError):
        print("Uncertain send; read back only", flush=True)
    return task


def run(args):
    previous, base = [], None
    for n in range(1, len(MINUTES) + 1):
        minutes = args.stage_budget = budget(args, n)
        task = dispatch(args, previous, base, n)
        sent = time.monotonic()
        deadline = sent + (minutes + 5) * 60
        confirmed = False
        while time.monotonic() < deadline:
            time.sleep(15)
            try:
                messages = history(args.room)
            except (OSError, subprocess.SubprocessError):
                continue
            require(messages[:len(previous)] == previous, "changed history")
            stage = messages[len(previous):]
            if not stage:
                require(not confirmed and time.monotonic() - sent < 180, "dispatch unconfirmed")
                continue
            require(stage[0]["sender_id"] == args.human and stage[0]["sender_type"] == "User"
                    and audit.direct(stage[0]) == ([args.ids[0]], task)
                    and all(m["sender_type"] == "Agent" for m in stage[1:]), "unexpected input")
            if not confirmed:
                print(f"S{n} confirmed", stage[0]["inserted_at"], flush=True)
                confirmed = True
            last = stage[-1]
            to, body = audit.direct(last)
            if last["sender_id"] != args.ids[0] or to != [args.human]:
                continue
            if body.startswith("FINAL BLOCKED"):
                print(f"S{n} BLOCKED; no more dispatches", flush=True)
                return
            require(body.startswith("FINAL ACCEPTED "), "unexpected final")
            with turn_guard.open_db() as db:
                records = turns(db, args.repo)
            if not records or any(t["status"] != "finished" for t in records):
                continue
            head = verify(args, stage, task, base, n)
            require(history(args.room) == messages, "changed before freeze")
            freeze(args.repo / f"stage-{n}")
            require(revisions(args.repo, base, n)[-1] == head, "changed on freeze")
            print(f"S{n} verified", head, last["inserted_at"], flush=True)
            previous, base = messages, head
            break
        else:
            turn_guard.stop_all(args.room, args.peers, "stage deadline")
            raise TimeoutError


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    limit = parser.add_mutually_exclusive_group()
    limit.add_argument("--second-until", type=int,
                       help="Short independent run: absolute Unix cutoff and public simulator checks")
    limit.add_argument("--extended-until", type=int,
                       help="Extended independent run: absolute Unix cutoff and public simulator checks")
    for key in ("kit", "repo", "checks"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("kit-revision", "guard", "containers", "room", "human", "tag"):
        parser.add_argument("--" + key, required=True)
    for key in ("peers", "ids"):
        parser.add_argument("--" + key, nargs=3, required=True)
    args = parser.parse_args()
    try:
        for value in [args.room, args.human, args.tag, *args.ids]:
            require(str(UUID(value)) == value, "bad id")
        require(len(set(args.peers)) == 3 and len(set([*args.ids, args.human])) == 4,
                "duplicate identity")
        require(re.fullmatch("[a-f0-9]{40}", args.kit_revision), "bad kit revision")
        for path in (args.repo, args.kit, args.checks):
            require(path.resolve(strict=True) == path and path.is_dir(), "bad directory")
        require(not args.checks.is_relative_to(args.repo), "bad checks")
        run(args)
    except Exception as exc:
        raise SystemExit("Relay halted: " + type(exc).__name__) from None
