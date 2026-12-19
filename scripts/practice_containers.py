"""Bound disposable Docker services belonging to one practice run."""
import argparse
import json
import re
import subprocess
import time
from uuid import UUID


LABEL = "ai.darktwins.practice"
MAX_LIVE = 2


def docker(*args):
    return subprocess.run(
        ["docker", *args], check=True, capture_output=True, text=True, timeout=15
    ).stdout


def reconcile(run, *, closing=False):
    tag = str(UUID(str(run)))
    ids = docker("ps", "--no-trunc", "--quiet", "--filter", f"label={LABEL}={tag}").split()
    keep = 0 if closing else MAX_LIVE
    if len(ids) <= keep:
        return
    if len(set(ids)) != len(ids) or any(not re.fullmatch("[0-9a-f]{64}", i) for i in ids):
        raise ValueError("unexpected Docker IDs")

    # Labels are immutable. Recheck them on full IDs, never on reusable names.
    fmt = '{{json .Id}} {{json .State.StartedAt}} {{json (index .Config.Labels "' + LABEL + '")}}'
    rows = docker("container", "inspect", "--format", fmt, *ids).splitlines()
    live = []
    for row in rows:
        cid, started, actual = map(json.loads, row.split())
        if actual != tag or cid not in ids or not isinstance(started, str):
            raise ValueError("container identity mismatch")
        live.append((started, cid))
    if sorted(ids) != sorted(cid for _, cid in live):
        raise ValueError("incomplete Docker inspection")

    # Preserve the pair already running, not a third accidental launch.
    for _, cid in sorted(live)[keep:]:
        print("deadline" if closing else "over limit", cid[:12], flush=True)
        docker("stop", "--timeout", "3", cid)


def watch(run, seconds):
    if seconds <= 0:
        raise ValueError("positive budget required")
    deadline = time.monotonic() + seconds
    failures = 0
    while True:
        closing = time.monotonic() >= deadline
        try:
            reconcile(run, closing=closing)
        except (OSError, subprocess.SubprocessError, ValueError, TypeError) as exc:
            print("inventory unavailable:", type(exc).__name__, flush=True)
            failures += 1
            if closing and failures >= 3:
                return 1
        else:
            if closing:
                return 0
            failures = 0
        time.sleep(3 if closing else min(3, max(0, deadline - time.monotonic())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=UUID)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seconds", type=int)
    mode.add_argument("--close", action="store_true")
    args = parser.parse_args()
    if args.close:
        reconcile(args.run, closing=True)
    else:
        raise SystemExit(watch(args.run, args.seconds))
