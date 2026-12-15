"""Render a four-stage practice summary from Band text and per-dispatch reports."""
import argparse
import json
import sys
from pathlib import Path

from .check_delivery import NotVerified, dispatch_window, final_verdict, timestamp, verify
from .summary_card import render_summary


def summarize(page, lead, reviewer, entries):
    messages = sorted(page["messages"], key=timestamp)
    rows = [dict(stage=n, status="pending", passed=0, total=0, elapsed_s=0, reason="")
            for n in range(1, 5)]
    seen = set()
    previous = None
    for number, dispatch, report in sorted(entries, key=lambda item: item[0]):
        if not 1 <= number <= 4 or number in seen:
            raise ValueError("invalid or duplicate stage")
        seen.add(number)
        window = dispatch_window(messages, dispatch)
        start = timestamp(window[0])
        if previous is not None and start <= previous:
            raise ValueError("reused or out-of-order dispatch")
        previous = start
        stage = str(number)
        counts = report["checks"][stage]
        passed, total = counts["passed"], counts["collected"]
        if type(passed) is not int or type(total) is not int or not 0 <= passed <= total:
            raise ValueError("invalid counts")
        row = rows[number - 1]
        row.update(passed=passed, total=total)
        end = timestamp(window[-1])
        try:
            verify(page, report, lead, reviewer, report["revision"], stage, dispatch)
            final = next(m for m in window if m["sender_type"] == "Agent"
                         and m["sender_id"] == lead and final_verdict(m["content"]))
            end = timestamp(final)
            row.update(status="accepted")
        except NotVerified as error:
            row.update(status="blocked", reason=str(error))
        row["elapsed_s"] = round((end - start).total_seconds())
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lead")
    parser.add_argument("reviewer")
    parser.add_argument("--stage", nargs=3, action="append", required=True,
                        metavar=("N", "DISPATCH_ID", "REPORT"))
    args = parser.parse_args()
    try:
        entries = [(int(n), dispatch, json.loads(Path(path).read_text(encoding="utf-8")))
                   for n, dispatch, path in args.stage]
        rows = summarize(json.load(sys.stdin), args.lead, args.reviewer, entries)
    except (ValueError, TypeError, KeyError, AttributeError, OSError):
        parser.exit(2, "Invalid summary input; check dispatch IDs and stage reports.\n")
    sys.stdout.write(render_summary(rows))
    return 0 if all(row["status"] == "accepted" for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
