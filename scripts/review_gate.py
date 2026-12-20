"""Check one offline review request, not a verdict, delivery or proof of reading."""
import json
import os
import re
import subprocess
import sys

from . import audit_handoff as audit
from .audit_handoff import Fail, Review, consume, direct, lines, opening

FULL = r"[0-9a-fA-F]{40}"
HEADER = re.compile(rf"COMMIT:[ \t]+({FULL})(?:[ \t]+PARENT:[ \t]+({FULL}))?")
PARENT = re.compile(rf"PARENT:[ \t]+({FULL})")
# Use ASCII token boundaries: a SHA may sit next to Chinese prose.
TITLE_REF = re.compile(r"\b[0-9a-f]{7,}[a-z0-9]*\b", re.I | re.ASCII)
FIELD = re.compile(r"(?:COMMIT|PARENT)\s*[:：]", re.I)
BODY_REF = re.compile(r"(?<![a-z0-9])[0-9a-f]{7,}(?![a-z0-9])", re.I | re.ASCII)
PRACTICE_LABEL = re.compile(
    r"(?<!\S)--label ai\.darktwins\.practice="
    r"([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})(?=\s|$)")
DOCKER_FILTER = re.compile(
    r"(?<!\w)docker ps --filter label=ai\.darktwins\.practice=([0-9a-f-]+)(?=\s|$)")
# A command result can corroborate COMMIT, but never establish it.
HEAD_CHECK = re.compile(
    rf"(?:-\s+)?HEAD:\s+(`?)git rev-parse HEAD\1\s+printed\s+(`?)({FULL})\2"
    r"(?:\s+[—–-]\s+exactly the required revision)?"
    r"(?:;\s+(?:repository state untouched|working tree clean))?[.]?")
HEAD_GUIDANCE = re.compile(
    r"\b(?:confirm|verify)(?: yourself)? (?:that )?it is (?:the )?clean HEAD(?=[ ,;]|\.(?!\.)|$)"
    r"|\bfull 40-character HEAD commit ID (?:you )?(?:verified|checked)\b", re.I | re.ASCII)
TITLE_FIELD = re.compile(r"\b(?:commit|revision|sha|parent)\s*[:：=]\s*", re.I | re.ASCII)
VERDICT_GUIDANCE = re.compile(r"\bthis\s+exact\s+revision\s*[:：]\s*$", re.I | re.ASCII)


def single(body):
    if not body:
        raise Review("invalid_message")
    if audit.inline_fragment(body):
        raise Review("ambiguous_parts")
    if audit.UNCLEAR.match(opening(body)):
        raise Review("ambiguous_handoff")


def primary(body, practice_label=None):
    """Never extract an identity from examples, quotations or prose."""
    match = HEADER.fullmatch(body[0])
    if not match:
        if FIELD.match(opening(body)):
            raise Review("ambiguous_revision")
        return None
    current, parent = match.groups()
    tail = body[1:]
    if tail and (second := PARENT.fullmatch(tail[0])):
        if parent:
            raise Review("ambiguous_revision")
        parent = second[1]
        tail = tail[1:]
    if not tail or audit.SUMMARY_LABEL.match(opening(tail)):
        raise Review("ambiguous_report")
    repeated = False
    for line in tail:
        # A declared UUID in a Docker filter is not a pair of abbreviated SHAs.
        # Only mask it for this check; relay() still compares the original lines.
        refs = line
        if practice_label:
            refs = DOCKER_FILTER.sub(
                lambda m: "docker ps" if m[1] == practice_label else m[0], line)
        check = HEAD_CHECK.fullmatch(line)
        if check:
            if repeated or check[3].lower() != current.lower() or line not in audit.unquoted(tail):
                raise Review("ambiguous_revision")
            repeated = True
        elif (FIELD.match(opening([line])) or BODY_REF.search(refs)
              or re.match(r"HEAD\s*[:：]", opening([line]), re.I)):
            raise Review("ambiguous_revision")
    if audit.SHORT.search("\n".join(tail)):
        raise Review("ambiguous_revision")
    return current.lower(), parent.lower() if parent else None


def source(history, spec, lead, builder, reviewer):
    """Look back only as far as this request's delegation or a spent turn.

    A previous review consumes the opportunity even if *that* relay was
    defective. We need no verdict from the earlier cycle to inspect this one.
    """
    report = identity = None
    labels = set(PRACTICE_LABEL.findall("\n".join(spec)))
    practice_label = next(iter(labels)) if len(labels) == 1 else None
    notices = []
    for index in range(len(history) - 1, -1, -1):
        message = history[index]
        sender = message["sender_id"]
        if sender not in (lead, builder):
            continue
        recipients, text = direct(message)
        body = lines(text)
        if sender == lead and audit.FINAL.match(opening(body)):
            break
        recipient = audit.recipient_of(recipients)
        if sender == lead and recipient == reviewer:
            if not audit.NOTICE.match(opening(body)):
                break
        elif sender == lead and recipient == builder:
            single(body)
            if audit.NOTICE.match(opening(body)) or audit.receipt_revisions(body):
                continue
            consume(body, spec, "missing_spec_line")
            if not re.match(r"(?:Implement|Repair|Fix|Rework)\b", opening(body), re.I) and body[0] != spec[0]:
                raise Review("ambiguous_handoff")
            if report is None:
                break
            # A pasted copy of an already handed-off report is not fresh
            # even if a new assignment and a new message ID wrap it.
            reject_replay(history[:index], lead, builder, reviewer, identity[0])
            current, parent = identity
            for notice in notices:
                audit.check_summary(notice, current, {parent} if parent else set())
            return report, identity
        elif sender == builder and recipient == lead:
            single(body)
            if audit.NOTICE.match(opening(body)):
                if not report:
                    notices.append([audit.SUMMARY_LABEL.sub("", opening(body)), *body[1:]])
                continue
            parsed = primary(body, practice_label)
            if parsed:
                if report and report != body:
                    raise Review("ambiguous_report")
                report, identity = body, parsed
    raise Fail("missing_fresh_report")


def reject_replay(older, lead, builder, reviewer, current):
    seen = False
    for message in older:
        recipients, text = direct(message)
        body = lines(text)
        if message["sender_id"] == builder and recipients == [lead] and body:
            match = HEADER.fullmatch(body[0])
            if match and match[1].lower() == current:
                seen = True
        if (seen and message["sender_id"] == lead and recipients == [reviewer]
                and not audit.NOTICE.match(opening(body))
                and not audit.FINAL.match(opening(body))):
            raise Fail("missing_fresh_report")


def check_titles(titles, current):
    target_seen = False
    for line in titles:
        plain = re.sub(r"[*_`]", "", line)
        first_end = None
        for ref in TITLE_REF.finditer(plain):
            # A full hash followed by a Git selector is not a literal object ID.
            if (not re.fullmatch(FULL, ref[0])
                    or re.match(r"[~^]|@\{|:\S|\.\.", plain[ref.end():])):
                raise Review("ambiguous_revision")
            if ref[0].lower() != current:
                raise Fail("revision_mismatch")
            if first_end is None:
                first_end = ref.end()
        # Only a verified literal ID on this line can anchor HEAD guidance.
        # Keep every other selector visible, including ones after the guidance.
        selectors = plain
        if first_end is not None:
            selectors = plain[:first_end] + HEAD_GUIDANCE.sub(" ", plain[first_end:])
        if re.search(r"\b(?:HEAD\b|refs/)|\b(?:review|commit|revision|sha|parent)[\s:=]+--",
                     selectors, re.I | re.ASCII):
            raise Review("ambiguous_revision")
        for field in TITLE_FIELD.finditer(plain):
            value = plain[field.end():]
            if re.match(FULL + r"\b", value, re.ASCII):
                continue  # All hashes, not just the first, were checked above.
            # A verdict instruction may refer back to a target, not define it.
            if ((target_seen or (first_end is not None and first_end <= field.start()))
                    and VERDICT_GUIDANCE.search(plain[:field.end()])
                    and re.match(r"(?:ACCEPT|REJECT)\b", value, re.ASCII)):
                continue
            raise Review("ambiguous_revision")
        target_seen = target_seen or first_end is not None


def relay(body, spec, report, current):
    """F11 ordered exact lines. The report must follow the original task."""
    extra = consume(body, spec, "missing_spec_line")
    # Locate the end of the consumed task. No title or task line can
    # double as the first line of a missing implementation report.
    pos = 0
    for line in spec:
        pos = body.index(line, pos) + 1
    headers = extra[:pos - len(spec)]
    if not re.match(r"Review\b", opening(body), re.I) and body[0] != spec[0]:
        raise Review("ambiguous_handoff")
    surplus = consume(body[pos:], report, "missing_report")
    check_titles(headers + surplus, current)


def verify(page, dispatch_id, review_id, lead, builder, reviewer, repo):
    stage = audit.window(page, dispatch_id)
    recipients, task = direct(stage[0])
    if (audit.recipient_of(recipients) != lead or not task
            or stage[0]["sender_id"] in (lead, builder, reviewer)):
        raise Fail("invalid_dispatch")
    spec = lines(task)
    if audit.inline_fragment(spec):
        raise Review("ambiguous_parts")
    index = next((i for i, m in enumerate(stage) if m["id"] == review_id), None)
    if not index:
        raise Fail("invalid_review")
    candidate = stage[index]
    recipients, text = direct(candidate)
    body = lines(text)
    if (candidate["sender_type"] != "Agent" or candidate["sender_id"] != lead
            or audit.recipient_of(recipients) != reviewer
            or audit.FINAL.match(opening(body)) or audit.NOTICE.match(opening(body))):
        raise Fail("invalid_review")
    single(body)
    report, (current, parent) = source(stage[1:index], spec, lead, builder, reviewer)
    relay(body, spec, report, current)
    verify_history(repo, current, parent)


def verify_history(repo, current, parent):
    # Ignore inherited repository overrides, replace refs and grafts. Never
    # fetch absent objects or permit a transport, including file://.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=":", GIT_OPTIONAL_LOCKS="0",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_GRAFT_FILE=os.devnull, GIT_TERMINAL_PROMPT="0")

    def git(*args, data=b""):
        try:
            result = subprocess.run(
                ["git", "--no-replace-objects", "-c", "core.commitGraph=false",
                 "-c", "advice.graftFileDeprecated=false", *args],
                input=data, cwd=repo, capture_output=True, timeout=20, env=env)
        except (OSError, subprocess.SubprocessError, ValueError):
            raise Review("git_unavailable") from None
        if result.returncode or result.stderr:
            raise Review("git_unavailable")
        return result.stdout.splitlines()

    # Some older Git versions do not implement GIT_NO_LAZY_FETCH. Reject
    # partial clones before even dereferencing HEAD on those installations.
    keys = git("config", "--name-only", "--list")
    if any(re.fullmatch(rb"extensions\.partialclone|remote\..*\.(promisor|partialclonefilter)",
                        key, re.I) for key in keys):
        raise Review("incomplete_repository")
    info = git("rev-parse", "--show-prefix", "--is-shallow-repository",
               "--show-object-format", "HEAD^{commit}")
    if (len(info) != 4 or info[:3] != [b"", b"false", b"sha1"]
            or not re.fullmatch(rb"[0-9a-f]{40}", info[3])):
        raise Review("invalid_repository")
    # Resolve against the local object store, not a tag peeled to a commit.
    # Only normalized full IDs from primary() can reach batch stdin.
    oid = current.encode("ascii")
    objects = git("cat-file", "--batch-check=%(objectname) %(objecttype)", data=oid + b"\n")
    if objects == [oid + b" missing"]:
        raise Fail("missing_commit")
    if objects != [oid + b" commit"]:
        raise Fail("not_commit")
    # Pin HEAD once. Inspect all direct parents, including merges, and allow
    # an earlier revision even if later work has already advanced HEAD.
    for row in git("rev-list", "--parents", info[3].decode("ascii"), "--"):
        commit, *parents = row.split()
        if commit == oid:
            if parent and parent.encode("ascii") not in parents:
                raise Fail("parent_mismatch")
            return
    raise Fail("not_ancestor")


def main():
    try:
        parser = audit.Parser(add_help=False, allow_abbrev=False)
        for name in ("dispatch-id", "review-id", "lead", "builder", "reviewer", "repo"):
            parser.add_argument("--" + name, action="append", required=True)
        values = vars(parser.parse_args())
        if any(len(v) != 1 for v in values.values()):
            raise Review("invalid_arguments")
        args = {name: v[0] for name, v in values.items()}
        if (not args["repo"].strip()
                or any(not audit.identifier(v) for k, v in args.items() if k != "repo")):
            raise Review("invalid_arguments")
        if len({args["lead"], args["builder"], args["reviewer"]}) != 3:
            raise Review("invalid_seats")
        page = json.load(getattr(sys.stdin, "buffer", sys.stdin),
                         object_pairs_hook=audit.unique, parse_constant=audit.invalid_constant)
        verify(page, **args)
        status, reasons, code = "pass", [], 0
    except Fail as error:
        status, reasons, code = "fail", [str(error)], 1
    except Review as error:
        status, reasons, code = "review", [str(error)], 2
    except (ValueError, OverflowError, RecursionError, OSError):
        status, reasons, code = "review", ["invalid_input"], 2
    print(json.dumps(dict(status=status, reasons=reasons)))
    sys.exit(code)


if __name__ == "__main__":
    main()
