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
HEX_REF = re.compile(r"\b[0-9a-fA-F]+\b")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                  r"(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-5][0-9])")
SHORT = re.compile(r"\b(?:built|commit|sha|revision|parent|accept|reject)[\s:#*=-]+[0-9a-f]{7,39}\b", re.I)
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
LABEL_BULLET = re.compile(r"^\s*(?:[-+]\s+|#{1,6}\s+|[0-9]+[.)]\s+)?")
BASELINE_CHECK = re.compile(r"(?:verified\s+)?baseline\s*[:：]\s*"
                            r"git\s+rev-parse\s+HEAD\s*(?:->|→|=)\s*", re.I)
TARGET = re.compile(r"[\s*_\x60:：—–-]+(" + SHA.pattern + r")")
SUMMARY_LABEL = re.compile(r"^(?:summary|recap|duplicate|摘要)\s*[:：—–-]\s*", re.I)
RECEIPT_REPORT = re.compile(
    r"(?:(?:status|progress(?: receipt)?|receipt)\s*[:：\]—–-]\s*)?"
    r"(?:(?:the )?(?:(?:implementation|builder) report|submission)"
    r"(?: for (?:revision )?r[0-9]+)?\s+(?:is|was|has been)\s+(?:validated|verified|checked)"
    r"|(?:I|we)\s+(?:validated|verified|checked)\s+(?:the )?"
    r"(?:(?:implementation|builder) report|submission)(?: for (?:revision )?r[0-9]+)?)"
    r"(?: against (?:the )?(?:repo(?:sitory)?|checkout))?\s*", re.I)
RECEIPT_REVISIONS = re.compile(
    r"\(\s*(?:current\s+)?(?:commit|revision)\s*[:：]?\s+(" + SHA.pattern + r")"
    r"\s*(?:\bon\b|[,;])\s*(?:base|parent)(?:\s+(?:commit|revision))?\s*[:：]?\s+("
    + SHA.pattern + r")\s*\)", re.I)
RECEIPT_HANDOFF = re.compile(
    r"(?:\s*[.;,]\s*|\s+)(?:and\s+)?"
    r"(?:(?:the )?same (?:revision|commit|submission)\s+(?:has been|was|is)\s+"
    r"(?:handed off|sent|submitted)|(?:I|we)\s+(?:handed off|sent|submitted)"
    r"\s+(?:the )?same (?:revision|commit|submission))"
    r"\s+for\s+(?:independent\s+)?review", re.I)
# A bare waiting notice is informational, without claiming a validated handoff.
WAIT_NOTICE = re.compile(r"(?:(?:status|progress|update|FYI)\s*[:：\]]\s*)?"
                         r"waiting(?:\s+for\s+(?:the\s+)?(?:review(?:\s+verdict)?|verdict))?[.!]?",
                         re.I)
RECEIPT_PENDING = re.compile(
    r"(?:\s*[.;,]\s*|\s+)(?:and\s+)?(?:(?:I am|we are)\s+)?"
    r"(?:awaiting|waiting for)\s+(?:the )?"
    r"(?:review(?:er's)? )?(?:verdict|decision)"
    r"(?: before (?:any |the )?final decision)?[.!]?", re.I)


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


def unquoted(body):
    """Only original report lines can establish roles, never an example or quote."""
    fence = None
    for line in body:
        delimiter = FENCE.fullmatch(line)
        if fence:
            if (delimiter and delimiter[1][0] == fence[0] and len(delimiter[1]) >= len(fence)
                    and not delimiter[2].strip()):
                fence = None
        elif delimiter:
            fence = delimiter[1]
        elif not line.startswith(">"):
            yield line
    if fence:
        raise Review("ambiguous_revision")


def references(body):
    """Read full or abbreviated IDs with local role labels; never infer a role by order."""
    for line in unquoted(body):
        plain = LABEL_BULLET.sub("", re.sub(r"[*_\x60]", "", line), count=1)
        for match in HEX_REF.finditer(plain):
            # A new field may follow a semicolon/comma or open a parenthetical.
            prefix = re.split(r"[;；|,，(（]", plain[:match.start()])[-1].strip()
            if PARENT.fullmatch(prefix):
                role = "parent"
            elif CURRENT.fullmatch(prefix):
                role = "current"
            elif BASELINE_CHECK.fullmatch(prefix):
                # Do not accept "B-prefix or C-prefix" as singular evidence.
                tail = re.split(r"[;；|,，]", plain[match.end():], maxsplit=1)[0].strip()
                if not re.fullmatch(r"[.。…]*", tail):
                    raise Review("ambiguous_revision")
                role = "baseline"
            else:
                role = None
            # Don't treat a label as parenthetical evidence if the group doesn't close.
            fragment = plain[:match.start()]
            for left, right in (("(", ")"), ("（", "）")):
                if (fragment.rfind(left) > fragment.rfind(right)
                        and right not in plain[match.end():]):
                    role = None
            if role or len(match[0]) >= 7:
                yield match[0].lower(), role


def report_revision(body):
    versions = hashes(body)
    if not versions:
        return None, set()
    current, parents, unlabeled, full = set(), set(), set(), set()
    suspicious_short = any(SHORT.search(line) for line in body)
    for token, role in references(body):
        if role == "baseline":
            # A baseline reference corroborates an already declared parent. It
            # cannot supply the parent or current ID, and an abbreviation must
            # uniquely identify the parent among the two declared revisions.
            if token not in parents and (
                    not 7 <= len(token) < 40 or len(current) != 1 or len(parents) != 1
                    or {sha for sha in current | parents if sha.startswith(token)} != parents):
                raise Review("ambiguous_revision")
            continue
        if len(token) != 40:
            if role or (len(token) < 40 and suspicious_short):
                raise Review("ambiguous_revision")
            continue
        if token not in versions:
            raise Review("ambiguous_revision")
        full.add(token)
        if role == "current":
            current.add(token)
        elif role == "parent":
            parents.add(token)
        else:
            unlabeled.add(token)
    if not full:
        raise Review("ambiguous_revision")
    if not parents and len(versions) == 1:
        return versions.pop(), parents  # Existing single-commit reports.
    if (len(current) != 1 or len(parents) != 1 or current & parents
            or unlabeled or versions != current | parents):
        raise Review("ambiguous_revision")
    return current.pop(), parents


def check_summary(body, version, parents):
    """Check claims against primary evidence without updating that evidence."""
    refs = list(references(body))
    if not hashes(body) and not any(role for _, role in refs):
        return
    known = {version} | parents
    seen, current = set(), False
    for token, role in refs:
        if len(token) != 40 and (role != "parent" or not 7 <= len(token) < 40):
            raise Review("ambiguous_revision")
        matches = {sha for sha in known if sha.startswith(token)}
        if len(matches) != 1:
            raise Review("ambiguous_revision")
        value = matches.pop()
        if role in ("parent", "baseline"):
            if value not in parents:
                raise Review("ambiguous_revision")
        elif value != version:
            raise Review("ambiguous_revision")
        else:
            current = True
        if len(token) == 40:
            seen.add(token)
    if not current or hashes(body) - seen:
        raise Review("ambiguous_revision")


def verdict_opening(line):
    clean = opening([line]).lstrip("\x60")
    prefix = VERDICT_HEADER.match(clean)
    if prefix:
        clean = clean[prefix.end():].lstrip("*_\x60 ")
    return clean


def receipt_revisions(body):
    """Recognize validated-report, review-handoff and waiting clauses, in full."""
    text = opening([" ".join(body)])
    clean = re.sub(r"[*_\x60]", "", text)
    # Even generic or stacked notice labels cannot hide a premature receipt.
    notice_label = NOTICE.match(clean) is not None
    while notice := NOTICE.match(clean):
        clean = clean[notice.end():].lstrip(" \t[:：]—–-")
    report = RECEIPT_REPORT.match(clean)
    if not report:
        if notice_label and RECEIPT_REPORT.search(clean):
            raise Review("ambiguous_receipt")
        return None
    revisions = RECEIPT_REVISIONS.match(clean, report.end())
    handoff = revisions and RECEIPT_HANDOFF.match(clean, revisions.end())
    if not handoff or not RECEIPT_PENDING.fullmatch(clean, handoff.end()):
        raise Review("ambiguous_receipt")
    version, parent = (sha.lower() for sha in revisions.groups())
    if hashes(body) != {version, parent}:
        raise Review("ambiguous_receipt")
    return version, parent


class Audit:
    def __init__(self):
        self.rounds = 0
        self.expected = "assignment"
        self.revisions = set()
        self.accepted = False
        self.report = None

    def receive_report(self, body):
        if self.report:
            if body == self.report:
                return
            if (self.expected == "assignment" and not self.accepted
                    and any(role == "current" and len(token) == 40 and token != self.version
                            for token, role in references(body))):
                raise Fail("out_of_order")
            check_summary(body, self.version, self.parents)
            # Same-revision echoes must not replace the original evidence.
            if hashes(body) and len(body) > len(self.report):
                raise Review("ambiguous_report")
            return
        version, parents = report_revision(body)
        if not version:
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
        target = TARGET.match(suffix)
        if not target:
            if re.fullmatch(r"[\s*_\x60:：—–-]*", suffix):
                raise Review("ambiguous_verdict")
            raise Review("ambiguous_revision")
        revision = target[1].lower()
        accepted = verdict[1] == "ACCEPT"
        duplicate = self.expected == "assignment" and self.rounds and accepted == self.accepted
        if self.expected != "verdict" and not duplicate:
            raise Fail("out_of_order")
        if revision != self.version or hashes(body) - ({self.version} | self.parents):
            raise Fail("revision_mismatch")
        # The exact first-line target is authoritative. Any additional parent
        # mention needs a role label and must match the implementation report.
        tail = [suffix[target.start(1):], *body[1:]]
        referenced = {revision}
        for token, role in references(tail):
            if role in ("parent", "baseline"):
                if token not in self.parents:
                    raise Fail("revision_mismatch")
            elif (role or len(token) == 40) and token != revision:
                raise Fail("revision_mismatch")
            elif len(token) < 40 and any(parent.startswith(token) for parent in self.parents):
                raise Review("ambiguous_revision")
            referenced.add(token)
        if hashes(body) - referenced:
            raise Review("ambiguous_revision")
        if duplicate:
            return  # A repeated decision is not another review.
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
            if edge == "assignment":
                receipt = receipt_revisions(body)
                if receipt:
                    if self.expected != "verdict":
                        raise Fail("out_of_order")
                    version, parent = receipt
                    if version != self.version or parent not in self.parents:
                        raise Fail("revision_mismatch")
                    continue
                if self.expected == "verdict":
                    if len(body) == 1 and WAIT_NOTICE.fullmatch(opening(body)):
                        continue
                    # Existing generic notice labels must not hide an ambiguous
                    # L→B message while we are waiting for the verdict.
                    raise Fail("out_of_order")
            if NOTICE.match(opening(body)):
                if edge == "report" and self.report:
                    summary = SUMMARY_LABEL.sub("", opening(body))
                    check_summary([summary, *body[1:]], self.version, self.parents)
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
