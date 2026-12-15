"""Cross-check one practice dispatch against a complete Band text page and isolated report."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path


def verify(page, report, lead, reviewer, revision, stage):
    if page.get("has_more") is not False:
        raise ValueError("incomplete room history")
    if (report.get("revision") != revision or not re.fullmatch(r"[0-9a-f]{40}", revision)
            or report.get("state") != "completed" or report.get("mode") != "isolated"
            or str(report.get("claimed_stage")) != stage
            or report.get("stages", {}).get(stage) != "pass"):
        raise ValueError("isolated report does not match the requested stage and revision")
    msgs = sorted(page["messages"], key=lambda m: datetime.fromisoformat(m["inserted_at"]))
    if (not msgs or msgs[0]["sender_type"] != "User" or lead == reviewer
            or sum(m["sender_type"] == "User" for m in msgs) != 1):
        raise ValueError("expected a single human dispatch")
    finals = []
    reviewed = False
    for m in msgs:
        if m["sender_type"] != "Agent":
            continue
        body = m["content"]
        if m["sender_id"] == reviewer:
            verdict = body.splitlines()[0] if body else ""
            reviewed = (revision in body and bool(re.search(r"\bACCEPT(?:ED)?\b", verdict))
                        and not re.search(r"\b(not|reject(?:ed)?|blocked)\b", verdict, re.I))
        if m["sender_id"] == lead:
            markers = re.findall(r"\bFINAL\s+(ACCEPTED|BLOCKED)\b", body)
            if markers and (not reviewed or revision not in body):
                raise ValueError("missing prior review or final revision")
            finals.extend(markers)
    if finals != ["ACCEPTED"]:
        raise ValueError("expected exactly one accepted final")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("lead")
    parser.add_argument("reviewer")
    parser.add_argument("revision")
    parser.add_argument("stage")
    args = parser.parse_args()
    try:
        verify(json.load(sys.stdin), json.loads(args.report.read_text()), args.lead,
               args.reviewer, args.revision, args.stage)
    except (ValueError, KeyError, TypeError, OSError) as error:
        sys.exit(f"NOT VERIFIED: {error}")
    print("PASS: isolated revision, prior reviewer reference, unique final")
