"""Observe already published review requests in a practice room. Never send."""
import json
import subprocess
import time

from . import audit_handoff as audit
from . import review_gate


def emit(status, reason, position=None):
    print(json.dumps(dict(status=status, reason=reason, position=position)), flush=True)


class Watch:
    def __init__(self, dispatch_id, lead, builder, reviewer, repo):
        self.dispatch = dispatch_id
        self.lead = lead
        self.reviewer = reviewer
        self.args = (lead, builder, reviewer, repo)
        self.history = []
        self.reviews = self.finals = self.code = 0

    def event(self, status, reason, position=None):
        if status == "fail":
            self.code = 1
        elif status == "review" and not self.code:
            self.code = 2
        emit(status, reason, position)

    def update(self, page):
        stage = audit.window(page, self.dispatch)
        recipients, task = audit.direct(stage[0])
        if recipients != [self.lead] or not task or stage[0]["sender_id"] in self.args[:3]:
            raise audit.Review("invalid_dispatch")
        # Ignore volatile CLI metadata but never silently revise prior evidence.
        history = [tuple(m[k] for k in ("id", "sender_id", "sender_type", "inserted_at", "content"))
                   for m in stage]
        if history[:len(self.history)] != self.history:
            raise audit.Review("history_changed")
        for i in range(len(self.history), len(stage)):
            m = stage[i]
            if m["sender_id"] != self.lead:
                continue
            targets, body = audit.direct(m)
            if audit.FINAL.match(audit.opening(audit.lines(body))):
                self.finals += 1
                if self.finals > 1:
                    self.event("review", "duplicate_final", i + 1)
                else:
                    self.event("observed", "final_seen", i + 1)
            elif self.reviewer in targets:
                self.reviews += 1
                try:
                    review_gate.verify(page, self.dispatch, m["id"], *self.args)
                except audit.Fail as exc:
                    self.event("fail", str(exc), i + 1)
                except audit.Review as exc:
                    self.event("review", str(exc), i + 1)
                else:
                    self.event("pass", "review_evidence", i + 1)
        self.history = history
        return any(m["sender_type"] == "User" and audit.timestamp(m) > audit.timestamp(stage[0])
                   for m in page["messages"])

    def finish(self, reason):
        if not self.reviews:
            self.event("review", "no_review")
        if not self.finals:
            self.event("review", "no_final")
        emit("end", reason)
        return self.code


def read_page(room, timeout):
    raw = subprocess.check_output(
        ["jam", "room", "messages", room, "--type", "text", "--json"],
        timeout=timeout, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    return json.loads(raw, object_pairs_hook=audit.unique, parse_constant=audit.invalid_constant)


def poll(watch, room, seconds):
    deadline = time.monotonic() + seconds
    errors = 0
    while (left := deadline - time.monotonic()) > 0:
        try:
            page = read_page(room, min(10, left))
        except (OSError, subprocess.SubprocessError):
            errors += 1
            if errors >= 3:
                raise audit.Review("read_failed") from None
            emit("retry", "read_failed")
        else:
            errors = 0
            if watch.update(page):
                return watch.finish("next_dispatch")
        time.sleep(max(0, min(5, deadline - time.monotonic())))
    if errors:
        raise audit.Review("read_failed")
    return watch.finish("deadline")


def main():
    try:
        parser = audit.Parser(add_help=False, allow_abbrev=False)
        for name in ("room", "dispatch-id", "lead", "builder", "reviewer", "repo"):
            parser.add_argument("--" + name, required=True)
        parser.add_argument("--seconds", type=int, default=1800)
        args = vars(parser.parse_args())
        seconds = args.pop("seconds")
        if (not 1 <= seconds <= 3600 or not args["repo"].strip()
                or len({args[k] for k in ("lead", "builder", "reviewer")}) != 3
                or args["room"].startswith("-")
                or any(not audit.identifier(v) for k, v in args.items() if k != "repo")):
            raise audit.Review("invalid_arguments")
        room = args.pop("room")
        return poll(Watch(**args), room, seconds)
    except audit.Review as exc:
        emit("error", str(exc))
    except (ValueError, OverflowError, RecursionError):
        emit("error", "invalid_input")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
