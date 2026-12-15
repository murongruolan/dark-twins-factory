"""Cross-check one practice dispatch against a complete Band text page and isolated report."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

if __package__:
    from .delivery_card import render_card
else:
    from delivery_card import render_card


class NotVerified(ValueError):
    """Only fixed, public-safe reasons may be shown on the card."""


def timestamp(message):
    # Python 3.10's fromisoformat does not accept Band's UTC suffix.
    return datetime.fromisoformat(message["inserted_at"].replace("Z", "+00:00"))


def dispatch_window(messages, dispatch_id):
    matches = [i for i, m in enumerate(messages) if m.get("id") == dispatch_id]
    if (not dispatch_id.strip() or len(matches) != 1
            or messages[matches[0]]["sender_type"] != "User"):
        raise NotVerified("派发 ID 必须唯一匹配一条人类消息")
    start = matches[0]
    end = next((i for i in range(start + 1, len(messages))
                if messages[i]["sender_type"] == "User"), len(messages))
    # A timestamp tie across a boundary could put a review in the wrong stage.
    for i in (start, end):
        if i == len(messages):
            continue
        for j in (i - 1, i + 1):
            if 0 <= j < len(messages) and timestamp(messages[i]) == timestamp(messages[j]):
                raise NotVerified("派发边界的消息时间有歧义")
    return messages[start:end]


def final_verdict(body):
    # A handoff may quote the entire dispatch, including its final-report format.
    # Only the opening verdict after Band mentions and Markdown is authoritative.
    prefix = re.sub(r"^(?:@\[\[[^\]\r\n]+\]\]|[\s#*_~`>+-])+", "", body)
    if not re.match(r"FINAL\s+(ACCEPTED|BLOCKED)\b", prefix):
        return None
    markers = re.findall(r"\bFINAL\s+(ACCEPTED|BLOCKED)\b", prefix)
    if len(markers) != 1:
        raise NotVerified("协调席重复发送最终报告")
    return markers[0]


def verify(page, report, lead, reviewer, revision, stage, dispatch_id=None):
    if page.get("has_more") is not False:
        raise NotVerified("房间记录不完整")
    if (report.get("revision") != revision or not re.fullmatch(r"[0-9a-f]{40}", revision)
            or report.get("state") != "completed" or report.get("mode") != "isolated"
            or str(report.get("claimed_stage")) != stage
            or report.get("stages", {}).get(stage) != "pass"):
        raise NotVerified("隔离报告未通过或与目标阶段、版本不匹配")
    msgs = sorted(page["messages"], key=timestamp)
    if dispatch_id is not None:
        # Band's cursor API can return total_pages=0 even with messages.
        if (page.get("next_cursor") or page.get("page", 1) != 1
                or page.get("total_pages", 1) not in (0, 1)):
            raise NotVerified("需要完整单页房间记录")
        msgs = dispatch_window(msgs, dispatch_id)
    if (not msgs or msgs[0]["sender_type"] != "User" or lead == reviewer
            or sum(m["sender_type"] == "User" for m in msgs) != 1):
        raise NotVerified("需要单次人工派发和独立审查席")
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
            marker = final_verdict(body)
            if marker == "BLOCKED":
                raise NotVerified("协调席报告阻塞")
            if marker and (not reviewed or revision not in body):
                raise NotVerified("缺少同一版本的独立验收或最终版本号")
            if marker:
                finals.append(marker)
    if finals != ["ACCEPTED"]:
        raise NotVerified("协调席重复发送最终报告" if finals else "协调席未发最终报告")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("lead")
    parser.add_argument("reviewer")
    parser.add_argument("revision")
    parser.add_argument("stage")
    parser.add_argument("--dispatch-id", help="human message ID starting the stage on a complete text page")
    parser.add_argument("--card", type=int, metavar="ELAPSED_SECONDS",
                        help="render Markdown using the measured run duration in seconds")
    args = parser.parse_args()
    if args.card is not None and args.card < 0:
        parser.error("duration must be non-negative")
    reason = ""
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        if args.card is not None:
            if report["revision"] != args.revision or not re.fullmatch(r"[0-9a-f]{40}", args.revision):
                sys.exit("NOT VERIFIED: cannot attribute counts to this revision")
            counts = report["checks"][args.stage]
            passed, total = counts["passed"], counts["collected"]
            if type(passed) is not int or type(total) is not int or not 0 <= passed <= total:
                sys.exit("NOT VERIFIED: invalid test counts")
        verify(json.load(sys.stdin), report, args.lead, args.reviewer, args.revision, args.stage,
               args.dispatch_id)
    except NotVerified as error:
        reason = str(error)
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        sys.exit("NOT VERIFIED: unreadable or malformed evidence")
    if args.card is not None:
        sys.stdout.write(render_card(status="blocked" if reason else "accepted",
                                     revision=args.revision, passed=passed, total=total,
                                     elapsed_s=args.card, reason=reason))
    if reason:
        sys.exit(f"NOT VERIFIED: {reason}")
    if args.card is None:
        print("PASS: isolated revision, prior reviewer reference, unique final")


if __name__ == "__main__":
    main()
