"""Post-run differential check. Run only against a reviewed, disposable clone."""
import argparse
import importlib.util
from pathlib import Path
from random import Random


def verify(calendar, seed=14, runs=100, steps=100):
    rng = Random(seed)
    for run in range(runs):
        subject = calendar()
        history = {}
        live = set()
        for step in range(steps):
            key = str(rng.randrange(14))
            room = rng.choice("abc")
            if rng.random() < 0.15:
                actual = subject.cancel(key)
                expected = "OK" if key in history else "MISSING"
                live.discard(key)
            else:
                start = rng.choice([0, 1, 4, 7, 10, True, False, 1440])
                end = rng.choice([1, 4, 7, 10, 15, 1440, 1441, True])
                request = room, start, end
                if type(start) is not int or type(end) is not int or not 0 <= start < end <= 1440:
                    expected = "INVALID"
                elif key in history:
                    expected = "OK" if history[key] == request else "CONFLICT"
                elif any(r == room and max(start, a) < min(end, b)
                         for r, a, b in map(history.get, live)):
                    expected = "BUSY"
                else:
                    history[key] = request
                    live.add(key)
                    expected = "OK"
                actual = subject.reserve(key, *request)
            if actual != expected:
                raise AssertionError((seed, run, step, expected, actual))
            for name in "abc":
                keys = sorted(k for k in live if history[k][0] == name)
                if subject.active(name) != keys:
                    raise AssertionError((seed, run, step, "active", name))
    return runs * steps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("delivery", args.clone / "booking.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    print(verify(module.Calendar), "operations verified")
