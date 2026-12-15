"""Read OpenCode usage for a dedicated single-run directory, including rotated sessions."""
import argparse
import json
from pathlib import Path

from .turn_guard import open_db


def totals(db, directory):
    # Session bindings can change on wake. Never group by just the last binding.
    rows = db.execute("""
        SELECT count(DISTINCT s.id), count(*),
               count(json_extract(m.data, '$.finish')),
               sum(json_extract(m.data, '$.tokens.total')),
               sum(json_extract(m.data, '$.tokens.input')),
               sum(json_extract(m.data, '$.tokens.output')),
               sum(json_extract(m.data, '$.tokens.reasoning')),
               sum(json_extract(m.data, '$.tokens.cache.read')),
               sum(json_extract(m.data, '$.tokens.cache.write')),
               count(json_extract(m.data, '$.tokens.total'))
        FROM session s JOIN message m ON m.session_id = s.id
        WHERE s.directory = ? AND json_extract(m.data, '$.role') = 'assistant'
    """, (str(directory),)).fetchone()
    sessions, messages, completed, total, inputs, outputs, reasoning, reads, writes, known = rows
    if not messages or messages != completed or messages != known:
        raise ValueError("no usage or incomplete session data")
    parts = (inputs, outputs, reasoning, reads, writes)
    if None in parts or min(parts) < 0 or sum(parts) != total:
        raise ValueError("inconsistent token breakdown")
    return dict(sessions=sessions, messages=messages, total=total, input=inputs,
                output=outputs, reasoning=reasoning, cache_read=reads, cache_write=writes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Fresh directory used for one drill only")
    args = parser.parse_args()
    with open_db() as db:
        print(json.dumps(totals(db, args.directory.resolve(strict=True))))
