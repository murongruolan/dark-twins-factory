"""Run explicitly requested follow-up stages in a dedicated, single-page toy room."""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .check_delivery import final_verdict, timestamp, verify
from .check_frozen import check
from .delivery_card import render_card
from .turn_guard import binding, jam, stop_all


def page(room, kind):
    result = json.loads(jam("room", "messages", room, "--type", kind, "--json"))
    if kind == "text" and (result["has_more"] or result.get("next_cursor")):
        raise ValueError("truncated room")
    return result


def select_dispatch(history, lead, base):
    """Use the previous final as an idempotency marker, not the wall clock."""
    messages = sorted(history["messages"], key=timestamp)
    if not messages:
        raise ValueError("empty room")
    last = messages[-1]
    if (last["sender_id"] != lead or final_verdict(last["content"]) != "ACCEPTED"
            or base not in last["content"]):
        raise ValueError("previous revision not the last accepted delivery")
    return last["id"]


def check_start(args):
    history = page(args.room, "text")
    report = json.loads(args.previous_report.read_text())
    if report.get("track") != "toy":
        raise ValueError("expected an isolated toy report")
    verify(history, report, args.lead, args.ids[2], args.base,
           str(args.start - 1), args.previous_dispatch)
    select_dispatch(history, args.lead, args.base)


def finished(tasks, participants, after):
    states = {}
    for msg in sorted(tasks, key=timestamp):
        if timestamp(msg) < after or not msg["content"].startswith("{"):
            continue
        event = json.loads(msg["content"])
        if event.get("event") in ("turn_started", "turn_complete"):
            states[msg["sender_id"]] = (event["event"], event.get("outcome"))
    return all(states.get(p) == ("turn_complete", "complete") for p in participants)


def wait_for_final(args, marker, guard, deadline):
    while time.monotonic() < deadline:
        if guard.poll() is not None:
            raise RuntimeError("guard exited")
        time.sleep(15)
        try:
            history = page(args.room, "text")
            msgs = sorted(history["messages"], key=timestamp)
            previous = next(i for i, m in enumerate(msgs) if m["id"] == marker)
            window = msgs[previous + 1:]
            if not window:
                continue
            if window[0]["sender_type"] != "User" or any(
                    m["sender_type"] == "User" for m in window[1:]):
                raise ValueError("unexpected human input")
            final = window[-1]
            if final["sender_id"] != args.lead:
                continue
            verdict = final_verdict(final["content"])
            if not verdict:
                continue
            if verdict == "BLOCKED":
                raise ValueError("coordinator blocked")
            if (finished(page(args.room, "task")["messages"], args.ids, timestamp(window[0]))
                    and time.monotonic() < deadline and guard.poll() is None):
                return history, window[0], final
        except subprocess.SubprocessError:
            # Only retry reads, never resend a dispatch after an ambiguous timeout.
            continue
    raise TimeoutError("practice deadline")


def run_stage(args, number, base):
    repo = args.repo
    marker = select_dispatch(page(args.room, "text"), args.lead, base)
    if (subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip() != base
            or subprocess.check_output(["git", "-C", repo, "status", "--porcelain"])
            or (repo / f"stage-{number}").exists()):
        raise ValueError("unexpected practice tree")
    for peer in args.peers:
        binding(jam("sessions", "--as", peer), args.room)
    if not args.checks.is_dir() or args.checks.resolve().is_relative_to(repo.resolve()):
        raise ValueError("output directory must be outside practice repository")
    out = args.checks / f"toy-s{number}-{base[:10]}"
    if out.exists():
        raise ValueError("existing check output")
    spec = (args.kit / "challenges" / "toy" / "spec" / f"stage-{number}.md").read_text()
    task = f"""@{args.peers[0]} New assignment: toy stage {number} only, 30 minutes, at most two repairs.
In {repo} copy stage-{number-1}/ forward to stage-{number}/ and extend only the copy.
Commit only stage-{number}/ using git -c user.name=SeatName -c user.email=seatname@factory.invalid with your own seat name. Earlier files are frozen.
Never read later specs or test sources. Use direct Band mentions only, no shared tasks.
Paste the complete task and spec to both delegates. Require full SHA, files, checks and gaps.
Reviewer independently verify clean committed HEAD, previous tree, documented startup and behavior.
For browser probes use {args.kit}/.venv/bin/python with Playwright Chromium already installed. Do not install extra drivers.
Run from {args.kit}: .venv/bin/python -m harness run --track toy --repo {repo} --stage {number} --mode isolated --out {out}
Use a fresh output path for retries. Reviewer starts with ACCEPT or REJECT and full SHA.
Send the dispatcher one FINAL ACCEPTED with full SHA after approval or FINAL BLOCKED with reason.
No status messages, extra acknowledgments or waiting loops. End after reporting.

{spec}"""
    deadline = time.monotonic() + 1800
    with subprocess.Popen([sys.executable, "-m", "scripts.turn_guard", args.room,
                           *args.peers, "--seconds", "1800"]) as guard:
        try:
            time.sleep(2)
            if guard.poll() is not None:
                raise RuntimeError("guard failed startup")
            print(f"S{number} dispatch attempt", datetime.now(timezone.utc), flush=True)
            jam("room", "send", args.room, "--mention", args.lead, task)
            history, dispatch, final = wait_for_final(args, marker, guard, deadline)
        except (Exception, KeyboardInterrupt):
            stop_all(args.room, args.peers, "relay interrupted")
            raise
        finally:
            guard.terminate()
    head = check(repo, base, number)
    report = json.loads((out / "report.json").read_text())
    if report.get("track") != "toy":
        raise ValueError("wrong track")
    verify(history, report, args.lead, args.ids[2], head, str(number), dispatch["id"])
    elapsed = round((timestamp(final) - timestamp(dispatch)).total_seconds())
    counts = report["checks"][str(number)]
    print(render_card(status="accepted", revision=head, passed=counts["passed"],
                      total=counts["collected"], elapsed_s=elapsed), flush=True)
    subprocess.run([sys.executable, "-m", "scripts.room_usage", args.room, *args.peers,
                    "--since", dispatch["inserted_at"]], check=True)
    return head


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("repo", "checks", "kit"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--room", required=True)
    parser.add_argument("--peers", nargs=3, required=True)
    parser.add_argument("--ids", nargs=3, required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--previous-dispatch", required=True)
    parser.add_argument("--previous-report", type=Path, required=True)
    parser.add_argument("--start", type=int, choices=(2, 3, 4), required=True)
    parser.add_argument("--end", type=int, choices=(2, 3, 4), required=True)
    args = parser.parse_args()
    args.lead = args.ids[0]
    if (not all(p.is_absolute() for p in (args.repo, args.checks, args.kit))
            or len(set(args.peers)) != 3 or len(set(args.ids)) != 3 or args.start > args.end):
        parser.error("check absolute paths, distinct seats and stage range")
    base = args.base
    try:
        check_start(args)
        for number in range(args.start, args.end + 1):
            base = run_stage(args, number, base)
    except Exception as error:
        # subprocess exceptions may contain the entire dispatch; never dump them.
        sys.exit(f"Relay halted: {type(error).__name__}. Inspect the room before any retry.")
