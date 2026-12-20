"""One-shot S3 -> S4 practice handoff. Never repair, resend or submit."""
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

from . import audit_handoff as audit
from . import check_delivery, check_frozen, review_gate, turn_guard
from .practice_timing import turns


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_room(room):
    for attempt in range(3):
        try:
            raw = turn_guard.jam("room", "messages", room, "--type", "text", "--json")
            return json.loads(raw, object_pairs_hook=audit.unique, parse_constant=audit.invalid_constant)
        except (OSError, subprocess.SubprocessError):
            if attempt == 2:
                raise
            time.sleep(3)


def window(page, dispatch, human):
    stage = audit.window(page, dispatch)
    require(stage[0]["sender_id"] == human and
            sum(m["sender_type"] == "User" for m in page["messages"]) == 1,
            "unexpected dispatch")
    return stage


def accepted(page, args, head):
    lead, builder, reviewer = args.ids
    stage = window(page, args.dispatch, args.human)
    require(len(stage) >= 6, "short history")
    audit.Audit().run(stage, lead, builder, reviewer)
    verdict, final = stage[-2:]
    for msg, sender, recipient, word in (
        (verdict, reviewer, lead, "ACCEPT"), (final, lead, args.human, "FINAL ACCEPTED")
    ):
        to, body = audit.direct(msg)
        require(msg["sender_id"] == sender and to == [recipient] and
                re.match(rf"^{word}[: ]+{head}\b", body), "wrong verdict or final")
    reviews = [m for m in stage if m["sender_id"] == lead and
               audit.direct(m)[0] == [reviewer]]
    require(reviews, "missing review")
    for review in reviews:
        review_gate.verify(page, args.dispatch, review["id"], *args.ids, args.repo)
    lower = audit.timestamp(reviews[-1]).timestamp() - 5
    upper = audit.timestamp(verdict).timestamp() + 5
    for path in args.checks.glob("f29-s3-review-*/report.json"):
        require(path.resolve() == path and path.stat().st_size < 4_000_000, "unsafe report")
        report = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=audit.unique)
        if report.get("revision") != head:
            continue
        started, ended = (datetime.fromisoformat(report[k].replace("Z", "+00:00"))
                          for k in ("started_at", "finished_at"))
        if not lower <= started.timestamp() <= ended.timestamp() <= upper:
            continue
        require(report.get("track") == "exposure" and report.get("highest_contiguous") == 3
                and all(report["stages"].get(str(n)) == "pass" for n in (1, 2, 3)),
                "stage chain")
        check_delivery.verify(page, report, lead, reviewer, head, "3", args.dispatch)
        return
    raise ValueError("no matching independent isolated report")


def ready(args):
    subprocess.run(["systemctl", "--user", "is-active", "--quiet", args.guard],
                   check=True, timeout=10)
    subprocess.run(["systemctl", "--user", "is-active", "--quiet", args.containers],
                   check=True, timeout=10)
    for peer in args.peers:
        turn_guard.binding(turn_guard.jam("sessions", "--as", peer), args.room)
    require(shutil.disk_usage(args.repo).free >= 2 * 1024**3, "low disk")
    require(not os.path.lexists(args.repo / "stage-4"), "existing next stage")
    require(not subprocess.check_output(["git", "-C", args.repo, "remote"], timeout=10),
            "not a local rehearsal")


def freeze(folder):
    # Never chmod a link target or a file shared with another checkout.
    paths = [folder, *folder.rglob("*")]
    for path in paths:
        require(not path.is_symlink() and (path.is_dir() or
                (path.is_file() and path.stat().st_nlink == 1)), "unsafe stage entry")
    for path in reversed(paths):
        path.chmod(path.stat().st_mode & 0o555)


def assignment(args, head):
    specs = []
    for n in range(1, 5):
        specs.append(subprocess.check_output(
            ["git", "-C", args.kit, "show",
             f"{args.kit_revision}:challenges/exposure/spec/stage-{n}.md"],
            timeout=15).decode("utf-8"))
    task = f"""Practice only. New assignment: Exposure stage 4 only, 200 minutes.
In {args.repo}, copy stage-3/ forward to stage-4/ from frozen HEAD {head}.
Make only the copy writable. Extend it into a complete standalone service with
Dockerfile, source and RUN.md. Commit only stage-4/. No history changes or push.
Follow the four cumulative specifications below, not tests. No official test
sources, credentials, outside artifacts or previous rooms. Use only this room
and assignment. No runtime outbound network. Standard build dependencies allowed.
Coordinator: delegate to {args.peers[1]} and require independent review by
{args.peers[2]} on the exact clean committed revision after every repair.
Use direct Band handoffs only. Include this complete dispatch and all four
specifications verbatim in each handoff except routing. No human questions,
approvals or progress posts. Send one direct FINAL ACCEPTED <full SHA> or
FINAL BLOCKED with reasons to the original human. Target a tested commit by
minute 105; reserve 95 minutes for independent review, repair and settlement.
This is a rehearsal of the increment, not certification of earlier stages.
Keep prior limitations explicit. Check new rules beyond shipped tests,
decision quality, transfer, durability, historical behavior and desktop/mobile
presentation. Give exact evidence, failures and gaps; do not overclaim.
For every manual disposable test service use --label ai.darktwins.practice={args.tag}
--cpus=2 --memory=3g and local-only test networking. Never put the label in
code or images. One service normally, at most two for transfer. Serialize heavy
tests and builds. Use private scratch storage, check disk and memory, clean up
only your own services in finally or traps, including before running the harness.
Do not change the harness. Both seats independently run from {args.kit}:
.venv/bin/python -B -m harness run --track exposure --repo {args.repo} --stage 4 --mode isolated --out {args.checks}/f29-s4-ROLE-UNIQUE
Replace ROLE with impl or review and UNIQUE with a fresh suffix. Keep reports;
verify continuous stages 1-4 on the submitted practice revision.
"""
    return task + "\n\n".join(specs)


def advance(page, args, deadline):
    ready(args)
    head = check_frozen.check(args.repo, args.base, 3)
    if args.frozen_head is not None:
        require(head == args.frozen_head, "read-only revision changed")
        stage = window(page, args.dispatch, args.human)
        elapsed = (audit.timestamp(stage[-1]) - audit.timestamp(stage[0])).total_seconds()
        require(elapsed <= 45 * 60, "late read-only decision")
    accepted(page, args, head)
    require(time.monotonic() < deadline, "stage deadline")
    require(window(read_room(args.room), args.dispatch, args.human) ==
            window(page, args.dispatch, args.human), "changed room")
    freeze(args.repo / "stage-3")
    require(check_frozen.check(args.repo, args.base, 3) == head, "revision changed")
    # Reserve the only attempt before opening the next spec. Never retry a send.
    marker = args.checks / f"f29-{args.dispatch}.attempt"
    marker.touch(mode=0o600, exist_ok=False)
    task = assignment(args, head)
    require(len(task.encode()) < 110000, "oversized dispatch")
    ready(args)
    require(window(read_room(args.room), args.dispatch, args.human) ==
            window(page, args.dispatch, args.human), "changed room")
    require(check_frozen.check(args.repo, args.base, 3) == head, "revision changed")
    require(time.monotonic() < deadline, "late dispatch")
    print("S3 verified; S4 dispatch attempt", head, flush=True)
    turn_guard.jam("room", "send", args.room, task, "--mention", args.ids[0])
    print("S4 send acknowledged", flush=True)
    return task


def run(args):
    first = window(read_room(args.room), args.dispatch, args.human)
    start = audit.timestamp(first[0]).timestamp()
    # The extra five minutes cover settlement and evidence checks, not review.
    budget = (50 if args.frozen_head is not None else 210) * 60
    remaining = budget - (time.time() - start)
    require(0 < remaining <= budget + 5, "outside relay window")
    deadline = time.monotonic() + remaining
    print("Watching S3; remaining seconds", int(remaining), flush=True)
    task = None
    while time.monotonic() < deadline:
        time.sleep(15)
        try:
            page = read_room(args.room)
        except (OSError, subprocess.SubprocessError):
            continue  # Reads only; the independent guard still owns shutdown.
        if task is None:
            stage = window(page, args.dispatch, args.human)
        else:
            users = sorted((m for m in page["messages"] if m["sender_type"] == "User"),
                           key=audit.timestamp)
            if len(users) == 1:
                continue
            require(len(users) == 2 and users[0]["id"] == args.dispatch and
                    users[1]["sender_id"] == args.human and
                    audit.direct(users[1]) == ([args.ids[0]], task.strip()), "unexpected S4")
            stage = audit.window(page, users[1]["id"])
        last = stage[-1]
        if last["sender_id"] != args.ids[0]:
            continue
        decision = check_delivery.final_verdict(last["content"])
        if decision is None:
            continue
        if task is not None or decision == "BLOCKED":
            print("S4" if task else "S3", decision, "no further dispatch", flush=True)
            return
        with turn_guard.open_db() as db:
            records = turns(db, args.repo)
        if not records or any(r["status"] != "finished" for r in records):
            continue
        task = advance(page, args, deadline)
        deadline = time.monotonic() + 210 * 60
    turn_guard.stop_all(args.room, args.peers, "practice stage deadline")
    raise TimeoutError


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-head", help="Pin an existing S3 revision for a 45-minute read-only review")
    for key in ("kit", "repo", "checks"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("base", "kit-revision", "guard", "containers", "room", "human", "dispatch", "tag"):
        parser.add_argument("--" + key, required=True)
    for key in ("peers", "ids"):
        parser.add_argument("--" + key, nargs=3, required=True)
    args = parser.parse_args()
    try:
        for value in [args.room, args.human, args.dispatch, args.tag, *args.ids]:
            require(str(UUID(value)) == value, "bad id")
        require(len(set(args.peers)) == 3 and len(set([*args.ids, args.human])) == 4,
                "non-distinct participants")
        require(re.fullmatch("[a-f0-9]{40}", args.kit_revision), "bad kit revision")
        if args.frozen_head is not None:
            require(re.fullmatch("[a-f0-9]{40}", args.frozen_head), "bad frozen revision")
        for path in (args.repo, args.kit, args.checks):
            require(path.resolve(strict=True) == path and path.is_dir(), "bad directory")
        require(not args.checks.is_relative_to(args.repo), "checks inside repo")
        run(args)
    except Exception as exc:
        # CLI exceptions can embed the full specification or a room identifier.
        raise SystemExit("Relay halted: " + type(exc).__name__) from None
