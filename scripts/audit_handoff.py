"""Audit direct handoffs in one complete, offline Band text page (not room.json)."""
import argparse
import json
import re
import sys
from itertools import pairwise

from .check_delivery import NotVerified, dispatch_window, timestamp


class Review(Exception):
    """Only constant reason codes may cross the CLI boundary."""


class Fail(Exception):
    """Missing or contradictory evidence."""


MENTION = re.compile(r"@\[\[([^\[\]\s]+)\]\]")
SHA = re.compile(r"\b[0-9a-fA-F]{40}\b")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                  r"(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-5][0-9])")
SHORT = re.compile(r"\b(?:built|commit|sha|revision|accept|reject)[\s:#*=-]+[0-9a-f]{7,39}\b", re.I)
NOTICE = re.compile(r"(?:status|progress|update(?=\s*[:：\]]|$)|notice|ack|received|FYI|waiting|"
                    r"in progress|still working|working on|summary|recap|duplicate)\b|"
                    r"状态|进度|通知|收到|已收到|摘要|正在|请等待", re.I)
UNCLEAR = re.compile(r"\b(?:do not|don't|not yet|no need|cancel(?:led)?|hold off|"
                     r"blocked|pending|not ready|not a (?:request|report|handoff))\b|"
                     r"不要|无需|暂不|尚未|未完成|暂停|取消|仅供参考", re.I)
PART = re.compile(r"(?P<open>[\[(（【]?)[ \t]*(?:part[ \t]+)?([0-9]+)[ \t]*"
                  r"(?:/|of\b)[ \t]*([0-9]+)(?P<close>[\])）】]?)(?=$|\s|[:：])[:：]?", re.I)
# Unsupported or embedded headers cannot silently become unnumbered evidence.
# A test count in prose ("checks 8/8") is not a part header.
PART_LIKE = re.compile(r"\bpart\s*#?\s*[0-9]|分片\s*[0-9]|"
                       r"(?:^|[\[(（【])\s*(?:第\s*)?[0-9]+\s*(?:[/／]|of\b)\s*[0-9]", re.I)
BRACKETS = {"": "", "[": "]", "(": ")", "（": "）", "【": "】"}


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[^\s\[\]\x00-\x1f]+", value)


def window(page, dispatch_id):
    if not isinstance(page, dict) or not isinstance(page.get("messages"), list):
        raise Review("invalid_page")
    if (page.get("has_more") is not False or page.get("next_cursor") not in (None, "")
            or type(page.get("page")) is not int or page["page"] != 1
            or type(page.get("total_pages")) is not int or page["total_pages"] not in (0, 1)):
        raise Review("incomplete_page")
    seen = set()
    for m in page["messages"]:
        if (not isinstance(m, dict) or not identifier(m.get("id"))
                or not identifier(m.get("sender_id")) or m.get("sender_type") not in ("Agent", "User")
                or not isinstance(m.get("content"), str) or not m["content"].strip()
                or not isinstance(m.get("inserted_at"), str) or not TIME.fullmatch(m["inserted_at"])):
            raise Review("invalid_message")
        if m["id"] in seen:
            raise Review("duplicate_id")
        seen.add(m["id"])
    messages = sorted(page["messages"], key=timestamp)
    try:
        stage = dispatch_window(messages, dispatch_id)
    except NotVerified:
        raise Review("invalid_dispatch")
    if any(timestamp(a) == timestamp(b) for a, b in pairwise(stage)):
        raise Review("ambiguous_order")
    return stage


def direct(message):
    body = message["content"].strip()
    match = MENTION.match(body)
    if not match:
        return None, ""
    body = body[match.end():].strip()
    if MENTION.match(body):
        raise Review("ambiguous_recipient")
    return match[1], body


def lines(body):
    return [s.strip() for s in body.splitlines() if s.strip()]


def deliveries(messages, routes):
    """Only join adjacent 1/n ... n/n headers on the same directed edge."""
    active = None
    for m in messages:
        recipient, body = direct(m)
        edge = routes.get((m["sender_id"], recipient))
        if active and edge != active:
            raise Review("ambiguous_parts")
        if not edge:
            continue
        part = PART.match(body)
        if not part:
            if active or any(PART_LIKE.search(s) for s in lines(body)):
                raise Review("ambiguous_parts")
            yield edge, lines(body)
            continue

        number, total = map(int, part.group(2, 3))
        payload = body[part.end():].strip()
        if (not payload or BRACKETS[part["open"]] != part["close"]
                or any(PART_LIKE.search(s) for s in lines(payload))):
            raise Review("ambiguous_parts")
        if not active:
            active, expected, count, chunks = edge, 1, total, []
        if number != expected or total != count or number > total:
            raise Review("ambiguous_parts")
        chunks.extend(lines(payload))
        if number == total:
            yield edge, chunks
            active = None
        expected += 1
    if active:
        raise Review("ambiguous_parts")


def consume(body, required, reason):
    """Match a case-sensitive subsequence; never spend a line twice."""
    rest = []
    i = 0
    for line in body:
        if i < len(required) and line == required[i]:
            i += 1
        else:
            rest.append(line)
    if i != len(required):
        raise Fail(reason)
    return rest


def hashes(body):
    return {sha.lower() for line in body for sha in SHA.findall(line)}


def opening(body):
    return body[0].lstrip("#*_- [【") if body else ""


class Audit:
    def __init__(self):
        self.rounds = 0
        self.expected = "assignment"
        self.revisions = set()
        self.accepted = False
        self.report = None

    def receive_report(self, body):
        versions = hashes(body)
        if len(versions) > 1 or (versions and SHORT.search(opening(body))):
            raise Review("ambiguous_revision")
        if not versions:
            return
        version = versions.pop()
        if self.report and version == self.version:
            # Same-revision echoes must not replace the original evidence.
            if len(body) > len(self.report):
                raise Review("ambiguous_report")
            return
        if self.expected != "report":
            raise Fail("out_of_order")
        if version in self.revisions:
            raise Fail("revision_mismatch")
        self.revisions.add(version)
        self.version, self.report = version, body
        self.expected = "review"

    def receive_verdict(self, body):
        verdict = re.match(r"(ACCEPT|REJECT)\b", opening(body))
        if not verdict:
            if re.search(r"\b(?:ACCEPT(?:ED)?|REJECT(?:ED)?)\b", opening(body), re.I):
                raise Review("ambiguous_verdict")
            return
        if (re.search(r"[?？]|\b(?:if|unless|pending|conditional(?:ly)?|maybe|not|"
                      r"blocked|accept(?:ed)?|reject(?:ed)?)\b",
                      opening(body)[verdict.end():], re.I)
                or any(re.match(r"(?:NOT\s+)?(?:ACCEPT(?:ED)?|REJECT(?:ED)?|BLOCKED)\b",
                                s.lstrip("#*_- "), re.I) for s in body[1:])):
            raise Review("ambiguous_verdict")
        if SHORT.search(opening(body)) or not SHA.search(opening(body)):
            raise Review("ambiguous_revision")
        accepted = verdict[1] == "ACCEPT"
        versions = hashes(body)
        if (self.expected == "assignment" and self.rounds and accepted == self.accepted
                and versions == {self.version}):
            return  # A repeated decision is not another review.
        if self.expected != "verdict":
            raise Fail("out_of_order")
        if versions != {self.version}:
            raise Fail("revision_mismatch")
        self.rounds += 1
        self.accepted = accepted
        self.expected = "assignment"

    def run(self, stage, lead, builder, reviewer):
        recipient, task = direct(stage[0])
        if recipient != lead or not task or stage[0]["sender_id"] in (lead, builder, reviewer):
            raise Fail("invalid_dispatch")
        spec = lines(task)
        routes = {(lead, builder): "assignment", (builder, lead): "report",
                  (lead, reviewer): "review", (reviewer, lead): "verdict"}
        for edge, body in deliveries(stage[1:], routes):
            if not body:
                raise Review("invalid_message")
            if NOTICE.match(opening(body)):
                if edge in ("report", "verdict") and self.report and hashes(body) - {self.version}:
                    raise Review("ambiguous_revision")
                if edge == "verdict":
                    opposite = "REJECT" if self.accepted else "ACCEPT"
                    if re.search(r"\b" + opposite + r"(?:ED)?\b", "\n".join(body), re.I):
                        raise Review("ambiguous_verdict")
                continue
            if edge != "verdict" and UNCLEAR.match(opening(body)):
                raise Review("ambiguous_handoff")
            if edge == "assignment":
                if self.expected != "assignment":
                    raise Fail("out_of_order")
                consume(body, spec, "missing_spec_line")
                self.accepted = False
                self.report = None
                self.expected = "report"
            elif edge == "report":
                self.receive_report(body)
            elif edge == "review":
                if self.expected != "review":
                    raise Fail("out_of_order")
                extra = consume(body, spec, "missing_spec_line")
                if hashes(extra) - {self.version}:
                    raise Fail("revision_mismatch")
                consume(extra, self.report, "missing_report")
                self.expected = "verdict"
            else:
                self.receive_verdict(body)

        if not self.accepted:
            if self.expected == "assignment" and self.rounds:
                raise Fail("rejected")
            raise Fail("missing_" + self.expected)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Review("invalid_arguments")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Review("invalid_json")
    return result


def invalid_constant(_):
    raise Review("invalid_json")


def main():
    audit = Audit()
    try:
        parser = Parser(add_help=False, allow_abbrev=False)
        for name in ("dispatch-id", "lead", "builder", "reviewer"):
            parser.add_argument("--" + name, required=True, action="append")
        args = parser.parse_args()
        if any(len(v) != 1 or not identifier(v[0]) for v in vars(args).values()):
            raise Review("invalid_arguments")
        seats = args.lead[0], args.builder[0], args.reviewer[0]
        if len(set(seats)) != 3:
            raise Review("invalid_seats")
        stream = getattr(sys.stdin, "buffer", sys.stdin)
        page = json.load(stream, object_pairs_hook=unique, parse_constant=invalid_constant)
        audit.run(window(page, args.dispatch_id[0]), *seats)
        status, reasons, code = "pass", [], 0
    except Fail as error:
        status, reasons, code = "fail", [str(error)], 1
    except Review as error:
        status, reasons, code = "review", [str(error)], 2
    except (ValueError, OverflowError, RecursionError, OSError):
        status, reasons, code = "review", ["invalid_input"], 2
    print(json.dumps(dict(status=status, rounds=audit.rounds, reasons=reasons)))
    sys.exit(code)


if __name__ == "__main__":
    main()
