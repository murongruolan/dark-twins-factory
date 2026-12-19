"""Fail closed on a stuck practice run. Use only with dedicated Band seats."""
import argparse
from contextvars import ContextVar
import re
import sqlite3
import subprocess
import time
from pathlib import Path
from uuid import UUID


CALL_LIMIT = 10
STOP_BUDGET = 90
STOP_ROUNDS = 3
BACKOFF = 2
# Do not change jam(*args): room_usage and toy_relay also use it. Scope a
# tighter deadline to this seat only, including the gap between read and stop.
_call_deadline = ContextVar("guard_call_deadline", default=None)


def jam(*args):
    timeout = CALL_LIMIT
    deadline = _call_deadline.get()
    if deadline is not None:
        timeout = min(timeout, deadline - time.monotonic())
        if timeout <= 0:
            raise TimeoutError("stop budget exhausted")
    return subprocess.run(
        ["jam", *args], capture_output=True, text=True, check=True, timeout=timeout
    ).stdout


def open_db():
    path = Path(subprocess.check_output(
        ["opencode", "db", "path"], text=True, timeout=10
    ).strip())
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)


class UnsafeBinding(ValueError):
    """Do not attempt a peer-wide stop for this seat in this shutdown."""


def binding(output, room):
    # Parse every nonempty line, not just occurrences of room=... uuid=....
    # A partial or unrecognised row can conceal a second room. Fail closed on
    # format drift, even at the cost of requiring an operator to stop the seat.
    active_rooms = 0
    unreadable = False
    session = None
    for line in output.splitlines():
        fields = line.split()
        if not fields:
            continue
        keys = {}
        for field in fields:
            match = re.fullmatch(r"(room|uuid)=(\(parked\)|[a-zA-Z0-9_.:-]+)", field)
            if match:
                key, value = match.groups()
                if key in keys or (key == "uuid" and value == "(parked)"):
                    unreadable = True
                keys[key] = value
                if key == "room" and value != "(parked)":
                    active_rooms += 1
                    if value != room or active_rooms > 1:
                        raise UnsafeBinding("not a dedicated seat for this room")
            elif re.search(r"\b(?:room|uuid)\b", field, re.IGNORECASE):
                unreadable = True
        if keys.keys() != {"room", "uuid"}:
            unreadable = True
        if keys.get("room") == room:
            session = keys.get("uuid")
    # Do not return early on a malformed line: the rest of an incomplete
    # snapshot can still prove an explicit conflict, but cannot prove safety.
    if unreadable or session is None:
        raise ValueError("incomplete or missing room binding")
    return session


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
    end = time.monotonic() + STOP_BUDGET
    # Pending is deliberately not "stopped", even after a timed-out stop.
    states = dict.fromkeys(peers, "stop unconfirmed")
    for round_no in range(STOP_ROUNDS):
        pending = [p for p, status in states.items() if status == "stop unconfirmed"]
        now = time.monotonic()
        if not pending or now >= end:
            break
        # Give each remaining round, and each seat in this round, a share of
        # the time. A slow first peer cannot spend all 90 s before its peers
        # get a first binding check. Unused time is available to later seats.
        rounds_left = STOP_ROUNDS - round_no
        round_end = now + (end - now) / rounds_left
        for index, peer in enumerate(pending):
            now = time.monotonic()
            if now >= round_end:
                break
            peer_end = now + (round_end - now) / (len(pending) - index)
            token = _call_deadline.set(min(end, peer_end))
            try:
                binding(jam("sessions", "--as", peer), room)
                if time.monotonic() < peer_end:
                    # check=True: zero exit acknowledges this command, not
                    # quiescence of every downstream worker or future rebind.
                    jam("stop", "--as", peer)
                    states[peer] = "stop acknowledged"
            except UnsafeBinding:
                states[peer] = "stop skipped (unsafe binding)"
            except (ValueError, subprocess.SubprocessError, OSError):
                pass  # Never log raw CLI output or exception detail.
            finally:
                _call_deadline.reset(token)
        if rounds_left > 1 and "stop unconfirmed" in states.values():
            delay = min(BACKOFF, end - time.monotonic())
            if delay > 0:
                time.sleep(delay)
    for peer, status in states.items():
        print(status + ":", peer, flush=True)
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
