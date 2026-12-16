"""Sum assistant usage in a dedicated OpenCode practice directory, across sessions.

Omit both bounds for a fresh single-run directory. Reuse requires non-overlapping
runs with no parallel tasks. Attribute messages by start time in [since_ms,
until_ms) using Unix milliseconds; allow enough time at the end for wrap-up.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys


def _window(since_ms, until_ms):
    if since_ms is None and until_ms is None:
        return "", ()
    if (type(since_ms) is not int or type(until_ms) is not int
            or not 0 <= since_ms < until_ms <= 2**63 - 1):
        raise ValueError("expected a pair of increasing nonnegative SQLite timestamps")
    return " AND m.time_created >= ? AND m.time_created < ?", (since_ms, until_ms)


def totals(db, directory, *, since_ms=None, until_ms=None):
    # The legacy schema need not have a time_created column. Bind all user input.
    window, bounds = _window(since_ms, until_ms)
    # SQLite may reorder predicates. Do not parse malformed unrelated rows;
    # in-scope malformed JSON still fails during SELECT rather than being skipped.
    query = """
        SELECT s.id, json_extract(m.data, '$.finish'),
               json_extract(m.data, '$.error') IS NOT NULL,
               json_extract(m.data, '$.tokens.total', '$.tokens.input',
                            '$.tokens.output', '$.tokens.reasoning',
                            '$.tokens.cache.read', '$.tokens.cache.write')
        FROM session s JOIN message m ON m.session_id = s.id
        WHERE s.directory COLLATE BINARY = ?
    """ + window + """
          AND CASE WHEN json_valid(m.data) THEN json_extract(m.data, '$.role') = 'assistant'
                   ELSE 1 END
    """
    rows = db.execute(query, (str(directory), *bounds))

    sessions = set()
    messages = 0
    counts = dict(total=0, input=0, output=0, reasoning=0, cache_read=0, cache_write=0)
    for session, finish, interrupted, tokens in rows:
        if interrupted or finish not in ("stop", "tool-calls"):
            raise ValueError("incomplete assistant message")
        # Multi-path extraction preserves JSON booleans and missing fields.
        values = json.loads(tokens)
        if (any(type(n) is not int or n < 0 for n in values)
                or values[0] != sum(values[1:])):
            raise ValueError("missing or inconsistent token breakdown")
        sessions.add(session)
        messages += 1
        for field, value in zip(counts, values):
            counts[field] += value
    if not messages:
        raise ValueError("no usage")
    return dict(sessions=len(sessions), messages=messages, **counts)


def open_db():
    # Unlike turn_guard's helper, never forward diagnostics from the child process.
    path = subprocess.check_output(
        ["opencode", "db", "path"], text=True, timeout=10, stderr=subprocess.DEVNULL
    ).strip()
    return sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True, timeout=2)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default errors can echo raw values or paths.
        self.exit(2, "Invalid arguments. See --help for usage.\n")


def _milliseconds(value):
    if not value.isascii() or not value.isdecimal():
        raise ValueError
    return int(value)


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("directory", type=Path, help="Dedicated practice directory")
    parser.add_argument("--since-ms", type=_milliseconds, help="Inclusive start")
    parser.add_argument("--until-ms", type=_milliseconds, help="Exclusive end")
    args = parser.parse_args(argv)
    try:
        _window(args.since_ms, args.until_ms)
    except ValueError:
        parser.error("invalid window")
    try:
        directory = args.directory.resolve(strict=True)
        with closing(open_db()) as db:
            result = totals(db, directory, since_ms=args.since_ms, until_ms=args.until_ms)
    except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.SubprocessError):
        print("Usage unavailable: check the directory, database and message completeness.",
              file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
