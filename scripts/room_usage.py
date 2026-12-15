"""Summarize dedicated OpenCode sessions, without exporting conversations."""
import argparse
from datetime import datetime
from uuid import UUID

from .turn_guard import binding, jam, open_db


def usage(db, session, since_ms=None):
    # A sitting seat can keep its previous session or start a fresh one on wake.
    window = "" if since_ms is None else " AND time_created >= ?"
    params = (session,) if since_ms is None else (session, since_ms)
    return db.execute("""
        SELECT json_extract(data,'$.modelID'), count(*),
               count(json_extract(data,'$.tokens.total')),
               sum(json_extract(data,'$.tokens.total')),
               sum(json_extract(data,'$.tokens.cache.read'))
        FROM message WHERE session_id=?
          AND json_extract(data,'$.role')='assistant'
          AND json_extract(data,'$.finish') IS NOT NULL
    """ + window + " GROUP BY 1", params).fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room", type=UUID)
    parser.add_argument("peers", nargs="+")
    parser.add_argument("--since", type=datetime.fromisoformat,
                        help="dispatch timestamp with UTC offset (current bindings only)")
    args = parser.parse_args()
    if args.since and args.since.tzinfo is None:
        parser.error("--since requires a UTC offset")
    start = int(args.since.timestamp() * 1000) if args.since else None
    with open_db() as db:
        print("seat model completed with_totals tokens cached_read")
        seen = set()
        for peer in args.peers:
            session = binding(jam("sessions", "--as", peer), str(args.room))
            if session == "-" or session in seen:
                raise SystemExit("unbound or duplicate session")
            seen.add(session)
            rows = usage(db, session, start)
            if not rows:
                raise SystemExit("no completed messages for " + peer)
            for row in rows:
                print(peer.split("/")[-1], *row)
