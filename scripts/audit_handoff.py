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
PART = re.compile(r"(?P<open>[\[(（【]?)[ \t]*(?P<label>part[ \t]+)?(?P<num>[0-9]+)[ \t]*"
                  r"(?P<sep>/|of\b)[ \t]*(?P<total>[0-9]+)(?P<close>[\])）】]?)"
                  r"(?=$|\s|[:：])[:：]?", re.I)
# Only an explicit numerator AND denominator can signal a fragment in the body.
# Ordinary sections ("PART 2 — ..."), cross-references and statistics are prose.
PART_LIKE = re.compile(r"^(?:[#*_\s]*[\[(（【]?\s*)"
                       r"(?:part|分片|第)\s*#?\s*[0-9]+\s*(?:[/／]|of\b)", re.I)
BRACKETS = {"": "", "[": "]", "(": ")", "（": "）", "【": "】"}
FENCE = re.compile(r"^(\x60{3,}|~{3,})(.*)$")
FINAL = re.compile(r"FINAL\s+(?:ACCEPTED|BLOCKED)\b")
VERDICT_HEADER = re.compile(r"REVIEW\s+VERDICT\s*(?:[-–—:：]\s*)"
                            r"(?:revision\s+r[0-9]+\s*[:：]\s*)?", re.I)
VERDICT_WORD = re.compile(r"\b(?:ACCEPT(?:ED)?|REJECT(?:ED)?)\b", re.I)
PARENT = re.compile(r"(?:parent|base|baseline)(?:\s+(?:commit|revision|sha|hash))?"
                    r"\s*[:：=]?\s*$|(?:父提交|父版本|基线提交)\s*[:：=]?\s*$", re.I)
CURRENT = re.compile(r"(?:(?:current|new|head|submitted|implementation)\s+)?"
                     r"(?:commit|revision|sha|hash|built|head)(?:\s+(?:sha|hash))?"
                     r"\s*[:：=]?\s*$|(?:当前提交|新提交|当前版本|提交)\s*[:：=]?\s*$", re.I)
LABEL_BULLET = re.compile(r"^\s*(?:(?:[-+]\s+)|(?:#{1,6}\s+))?")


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
    recipients = []
    while match := MENTION.match(body):
        recipients.append(match[1])
        body = body[match.end():].strip()
    return recipients, body


def recipient_of(recipients):
    if len(recipients) > 1:
        raise Review("ambiguous_recipient")
    return recipients[0] if recipients else None


def lines(body):
    return [s.strip() for s in body.splitlines() if s.strip()]


def fragment_header(body):
    part = PART.match(body)
    if (part and part["sep"].lower() == "of" and part["open"] and not part["label"]
            and not part["close"] and body[part.end():].strip()
            and not part[0].endswith((":", "："))):
        return None  # e.g. "(0 of 2 repairs)", rather than a numbered delivery.
    return part


def inline_fragment(body):
    # A second header at a body line start is ambiguous, unlike a prose reference.
    return any(PART_LIKE.match(s) or fragment_header(s.strip("#*_ "))
               for s in body)


def deliveries(messages, routes, lead):
    """Only join adjacent 1/n ... n/n headers on the same directed edge."""
    active = None
    for m in messages:
        recipients, body = direct(m)
        is_final = m["sender_id"] == lead and FINAL.match(opening(lines(body)))
        # Finals may address multiple seats. They neither supply handoff evidence
        # nor excuse a broken sequence of numbered fragments.
        edge = None if is_final else routes.get((m["sender_id"], recipient_of(recipients)))
        if active and edge != active:
            raise Review("ambiguous_parts")
        if not edge:
            continue
        body_lines = lines(body)
        part = fragment_header(body)
        if not part:
            if active or inline_fragment(body_lines):
                raise Review("ambiguous_parts")
            yield edge, body_lines
            continue

        number, total = int(part["num"]), int(part["total"])
        payload = lines(body[part.end():])
        if (not payload or BRACKETS[part["open"]] != part["close"] or inline_fragment(payload)):
            raise Review("ambiguous_parts")
        if not active:
            active, expected, count, chunks = edge, 1, total, []
        if number != expected or total != count or number > total:
            raise Review("ambiguous_parts")
        chunks.extend(payload)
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


def report_revision(body):
    # Interpret labels only in the report, never in the dispatcher text or a
    # summary copied by the coordinator. Keep the untouched lines for comparison.
    versions = hashes(body)
    if not versions:
        return None, set()
    if any(SHORT.search(line) for line in body):
        raise Review("ambiguous_revision")
    current, parents, unlabeled, unquoted = set(), set(), set(), set()
    fence = None
    for line in body:
        # A fenced example or quoted message is not an authoritative report field.
        delimiter = FENCE.fullmatch(line)
        if fence:
            if (delimiter and delimiter[1][0] == fence[0] and len(delimiter[1]) >= len(fence)
                    and not delimiter[2].strip()):
                fence = None
            continue
        if delimiter:
            fence = delimiter[1]
            continue
        if line.startswith(">"):
            continue
        unquoted.update(hashes([line]))
        plain = re.sub(r"[*_\x60]", "", line)
        for statement in re.split(r"[;；|,，]", plain):
            for match in SHA.finditer(statement):
                prefix = LABEL_BULLET.sub("", statement[:match.start()], count=1)
                if PARENT.fullmatch(prefix.strip()):
                    bucket = parents
                elif CURRENT.fullmatch(prefix.strip()):
                    bucket = current
                else:
                    bucket = unlabeled
                bucket.add(match[0].lower())
    if fence or not unquoted:
        raise Review("ambiguous_revision")
    if not parents and len(versions) == 1:
        return versions.pop(), parents  # Existing single-commit reports.
    if (len(current) != 1 or len(parents) != 1 or current & parents
            or unlabeled or versions != current | parents):
        raise Review("ambiguous_revision")
    return current.pop(), parents


def verdict_opening(line):
    clean = opening([line]).lstrip("\x60")
    prefix = VERDICT_HEADER.match(clean)
    if prefix:
        clean = clean[prefix.end():].lstrip("*_\x60 ")
    return clean


class Audit:
    def __init__(self):
        self.rounds = 0
        self.expected = "assignment"
        self.revisions = set()
        self.accepted = False
        self.report = None

    def receive_report(self, body):
        version, parents = report_revision(body)
        if not version:
            return
        if self.report and version == self.version:
            if parents and parents != self.parents:
                raise Review("ambiguous_revision")
            # Same-revision echoes must not replace the original evidence.
            if len(body) > len(self.report):
                raise Review("ambiguous_report")
            return
        if self.expected != "report":
            raise Fail("out_of_order")
        if version in self.revisions:
            raise Fail("revision_mismatch")
        self.revisions.add(version)
        self.version, self.parents, self.report = version, parents, body
        self.expected = "review"

    def receive_verdict(self, body):
        header = verdict_opening(body[0])
        verdict = re.match(r"(ACCEPT|REJECT)\b", header)
        if not verdict:
            if VERDICT_WORD.search(header) or VERDICT_HEADER.match(opening(body)):
                raise Review("ambiguous_verdict")
            return
        if (re.search(r"[?？]|\b(?:if|unless|pending|conditional(?:ly)?|maybe|not|"
                      r"blocked|accept(?:ed)?|reject(?:ed)?|provisional(?:ly)?|tentative(?:ly)?|"
                      r"subject\s+to|assuming)\b",
                      header[verdict.end():], re.I)
                or any(re.match(r"(?:NOT\s+)?(?:ACCEPT(?:ED)?|REJECT(?:ED)?|BLOCKED)\b",
                                verdict_opening(s), re.I) for s in body[1:])):
            raise Review("ambiguous_verdict")
        suffix = header[verdict.end():]
        if SHORT.search(header) or not re.match(r"[\s*_`:：—–-]+" + SHA.pattern, suffix):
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
        recipients, task = direct(stage[0])
        recipient = recipient_of(recipients)
        if recipient != lead or not task or stage[0]["sender_id"] in (lead, builder, reviewer):
            raise Fail("invalid_dispatch")
        spec = lines(task)
        routes = {(lead, builder): "assignment", (builder, lead): "report",
                  (lead, reviewer): "review", (reviewer, lead): "verdict"}
        for edge, body in deliveries(stage[1:], routes, lead):
            if not body:
                raise Review("invalid_message")
            if NOTICE.match(opening(body)):
                if edge == "report" and self.report and hashes(body):
                    summary = re.sub(r"^(?:summary|recap|duplicate|摘要)\s*[:：—–-]\s*", "",
                                     opening(body), flags=re.I)
                    version, parents = report_revision([summary, *body[1:]])
                    if version != self.version or parents - self.parents:
                        raise Review("ambiguous_revision")
                if edge == "verdict" and self.report and hashes(body) - {self.version}:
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
                if hashes(extra) - ({self.version} | self.parents):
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
