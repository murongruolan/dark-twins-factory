"""Summarize dedicated OpenCode sessions, without exporting conversations."""
import argparse
from uuid import UUID

from .turn_guard import binding, jam, open_db


def usage(db, session):
    return db.execute("""
        SELECT json_extract(data,'$.modelID'), count(*),
               count(json_extract(data,'$.tokens.total')),
               sum(json_extract(data,'$.tokens.total')),
               sum(json_extract(data,'$.tokens.cache.read'))
        FROM message WHERE session_id=?
          AND json_extract(data,'$.role')='assistant'
          AND json_extract(data,'$.finish') IS NOT NULL
        GROUP BY 1
    """, (session,)).fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room", type=UUID)
    parser.add_argument("peers", nargs="+")
    args = parser.parse_args()
    with open_db() as db:
        print("seat model completed with_totals tokens cached_read")
        seen = set()
        for peer in args.peers:
            session = binding(jam("sessions", "--as", peer), str(args.room))
            if session == "-" or session in seen:
                raise SystemExit("unbound or duplicate session")
            seen.add(session)
            rows = usage(db, session)
            if not rows:
                raise SystemExit("no completed messages for " + peer)
            for row in rows:
                print(peer.split("/")[-1], *row)
