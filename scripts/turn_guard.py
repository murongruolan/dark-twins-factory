"""Fail closed on a stuck practice run. Use only with dedicated Band seats."""
import argparse
import re
import sqlite3
import subprocess
import time
from pathlib import Path
from uuid import UUID


def jam(*args):
    return subprocess.run(
        ["jam", *args], capture_output=True, text=True, check=True, timeout=10
    ).stdout


def open_db():
    path = Path(subprocess.check_output(
        ["opencode", "db", "path"], text=True, timeout=10
    ).strip())
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)


def binding(output, room):
    # jam stop is peer-wide, never stop a peer serving another room.
    rows = re.findall(r"\broom=(\S+) uuid=(\S+)", output)
    active = [(r, s) for r, s in rows if r != "(parked)"]
    if len(active) != 1 or active[0][0] != room:
        raise ValueError("expected a dedicated single-room peer")
    return active[0][1]


def repeated(db, session):
    # Never load message bodies, credentials, or model output into the guard.
    return db.execute("""
        SELECT 1 FROM part
        WHERE session_id=? AND json_extract(data, '$.tool')='jam-runtime_jam_no_reply'
        AND json_extract(data, '$.state.input.message_id') IS NOT NULL
        GROUP BY json_extract(data, '$.state.input.message_id')
        HAVING count(*) >= 2 LIMIT 1
    """, (session,)).fetchone() is not None


def stop_all(room, peers, reason):
    print("BLOCKED:", reason, flush=True)
    for peer in peers:
        try:
            binding(jam("sessions", "--as", peer), room)
            jam("stop", "--as", peer)
            print("stop acknowledged:", peer, flush=True)
        except (ValueError, subprocess.SubprocessError, OSError):
            print("stop unconfirmed:", peer, flush=True)
    return 1


def watch(db, room, peers, seconds):
    deadline = time.monotonic() + seconds
    errors = 0
    while time.monotonic() < deadline:
        try:
            for peer in peers:
                session = binding(jam("sessions", "--as", peer), room)
                if session != "-" and repeated(db, session):
                    return stop_all(room, peers, "repeated no-reply: " + peer)
            errors = 0
        except (sqlite3.Error, ValueError, subprocess.SubprocessError, OSError):
            errors += 1
            if errors >= 3:
                return stop_all(room, peers, "monitor unavailable")
        time.sleep(min(4, max(0, deadline - time.monotonic())))
    return stop_all(room, peers, "elapsed time limit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room", type=UUID)
    parser.add_argument("peers", nargs="+")
    parser.add_argument("--seconds", type=int, required=True)
    args = parser.parse_args()
    if args.seconds <= 0 or len(set(args.peers)) != len(args.peers):
        parser.error("use distinct dedicated seats and a positive budget")
    with open_db() as conn:
        raise SystemExit(watch(conn, str(args.room), args.peers, args.seconds))
