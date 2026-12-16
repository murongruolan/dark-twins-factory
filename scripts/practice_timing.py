"""Compare OpenCode turns in a dedicated practice directory without reading message text."""
import argparse
import json
from pathlib import Path

from .turn_guard import open_db


def turns(db, directory):
    # A wake can rotate sessions. Attribute tools by message, not by the current binding.
    rows = db.execute("""
        SELECT m.session_id, m.time_created, json_extract(m.data, '$.role'),
               json_extract(m.data, '$.time.completed'),
               json_extract(m.data, '$.finish'),
               json_extract(m.data, '$.error') IS NOT NULL,
               min(p.time_created)
        FROM session s JOIN message m ON m.session_id = s.id
        LEFT JOIN part p ON p.message_id = m.id AND p.session_id = m.session_id
                        AND json_extract(p.data, '$.type') = 'tool'
        WHERE s.directory = ?
        GROUP BY m.id ORDER BY m.time_created, m.id
    """, (str(directory),))
    sessions, active, result = {}, {}, []
    for session, start, role, end, finish, error, tool in rows:
        if role == "user":
            turn = dict(session=sessions.setdefault(session, len(sessions) + 1),
                        start_ms=start, assistant_ms=None, first_tool_ms=None,
                        elapsed_ms=None, status="no_response")
            active[session] = turn
            result.append(turn)
        elif role == "assistant" and session in active:
            turn = active[session]
            if turn["assistant_ms"] is None:
                turn["assistant_ms"] = start - turn["start_ms"]
            if tool is not None and turn["first_tool_ms"] is None:
                turn["first_tool_ms"] = tool - turn["start_ms"]
            turn["elapsed_ms"] = None if end is None else end - turn["start_ms"]
            if error:
                turn["status"] = "error"
            elif finish == "stop":
                turn["status"] = "finished"
            else:
                turn["status"] = "unfinished"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    with open_db() as db:
        records = turns(db, args.directory.resolve(strict=True))
    if not records:
        raise SystemExit("no practice turns found")
    print(json.dumps(records))
