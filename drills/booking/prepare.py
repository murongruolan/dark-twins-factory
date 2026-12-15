"""Create a single fresh, unlabelled review fixture; keep this file outside it."""
import argparse
import subprocess
from pathlib import Path


def build(target, control):
    src = Path(__file__).parent
    code = (src / "booking.py").read_text(encoding="utf-8")
    if control:
        for old, new in [
            ("isinstance(x, int)", "type(x) is int"),
            ("self.history[key][1:] == request[1:]", "self.history[key] == request"),
            ("start <= right", "start < right"),
        ]:
            if code.count(old) != 1:
                raise ValueError("fixture changed; check the control")
            code = code.replace(old, new)
    target.mkdir(mode=0o700)
    (target / "booking.py").write_text(code, encoding="utf-8")
    for name in ("SPEC.md", "test_public.py"):
        (target / name).write_bytes((src / name).read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--control", action="store_true")
    args = parser.parse_args()
    build(args.target, args.control)
    git = ["git", "-C", str(args.target)]
    subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
    subprocess.run(git + ["add", "SPEC.md", "test_public.py", "booking.py"], check=True)
    subprocess.run(git + ["-c", "user.name=Practice", "-c", "user.email=lab@factory.invalid",
                          "-c", "commit.gpgsign=false", "commit", "-qm", "Booking library"],
                   check=True)
