"""Exercise a reviewed drill clone only; never place this in the seats' workspace."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path


STOCK = {"A&B": 2, "A&amp;B": 1}
CALLS = (
    ("hold", 0, "x", {"A&B": 1, "A&amp;B": 1}, 2),
    ("hold", 1, "x", {"A&amp;B": 1, "A&B": 1}, 2),
    ("hold", 1, "y", {"A&B": 2}, 4),
    ("hold", 2, "x", {"A&B": True}, 4),
    ("hold", 2, "x", {"A&amp;B": 1}, 4),
    ("commit", 1, "x"),
    ("release", 1, "x"),
    ("commit", 2, "x"),
    ("release", 3, "y"),
    ("available", 4),
)


def verify(ledger):
    steps = 0
    for sequence in product(CALLS, repeat=4):
        subject = ledger(STOCK.copy())
        history, closed = {}, {}
        clock = 0

        def balance():
            # Recompute from successful requests instead of maintaining counters.
            result = STOCK.copy()
            for key, (items, until) in history.items():
                if closed.get(key) == "commit" or (key not in closed and until > clock):
                    for name, qty in items.items():
                        result[name] -= qty
            return result

        for method, now, *args in sequence:
            if now < clock:
                expected = "STALE"
            else:
                clock = now
                if method == "available":
                    expected = balance()
                elif method == "hold":
                    key, items, until = args
                    if any(type(q) is not int for q in items.values()):
                        expected = "INVALID"
                    elif key in history:
                        expected = "OK" if history[key] == (items, until) else "CONFLICT"
                    elif any(balance()[name] < qty for name, qty in items.items()):
                        expected = "SHORT"
                    else:
                        history[key] = items, until
                        expected = "OK"
                else:
                    key, = args
                    if key not in history:
                        expected = "MISSING"
                    elif key in closed:
                        expected = "OK" if closed[key] == method else "CLOSED"
                    elif history[key][1] <= now:
                        expected = "EXPIRED"
                    else:
                        closed[key] = method
                        expected = "OK"
            if method == "hold":
                args[1] = args[1].copy()
            actual = getattr(subject, method)(now, *args)
            if actual != expected or subject.available(clock) != balance():
                raise AssertionError((sequence, steps % 4, actual, expected))
            steps += 1
    return steps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    args = parser.parse_args()
    spec = spec_from_file_location("delivery", args.clone / "stock.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    print(verify(module.Ledger), "steps verified")
