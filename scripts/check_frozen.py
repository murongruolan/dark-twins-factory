"""Check the linear practice history between two accepted stage revisions."""
import argparse
import re
import subprocess
from pathlib import Path


def check(repo, base, stage):
    if not re.fullmatch(r"[0-9a-f]{40}", base) or stage not in (2, 3, 4):
        raise ValueError("expected full previous revision and stage 2, 3 or 4")

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], timeout=15)

    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("expected repository root")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("uncommitted changes")
    head = git("rev-parse", "HEAD").decode().strip()
    prefix = f"stage-{stage}/"
    if git("ls-tree", base, prefix[:-1]):
        raise ValueError("next stage existed before dispatch")
    for number in range(1, stage):
        if git("cat-file", "-t", f"{base}:stage-{number}").strip() != b"tree":
            raise ValueError("missing earlier stage")
    history = git("rev-list", "--reverse", "--parents", f"{base}..{head}")
    previous = base
    for line in history.decode().splitlines():
        commit, *parents = line.split()
        if parents != [previous]:
            raise ValueError("expected linear history from the accepted revision")
        # Check every commit, not just the net diff: editing then reverting is not freezing.
        changed = git("diff", "--no-renames", "--name-only", "-z", previous, commit)
        if any(p and not p.startswith(prefix.encode()) for p in changed.split(b"\0")):
            raise ValueError(f"out-of-scope edit in {commit}")
        previous = commit
    if previous != head or head == base:
        raise ValueError("no new stage revision")
    for name in ("Dockerfile", "RUN.md"):
        if git("cat-file", "-t", f"{head}:{prefix}{name}").strip() != b"blob":
            raise ValueError(f"missing {name}")
    return head


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("base")
    parser.add_argument("stage", type=int)
    args = parser.parse_args()
    try:
        print(check(args.repo, args.base, args.stage))
    except (ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"NOT FROZEN: {error}\n")
