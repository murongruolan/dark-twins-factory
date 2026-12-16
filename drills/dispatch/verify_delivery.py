"""Independent post-run checks. Run only on a reviewed, disposable clone."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
from pathlib import Path
from random import Random


def check(actual, expected, case):
    if actual != expected:
        raise AssertionError((case, actual, expected))


def boundaries(queue):
    for order in permutations("zma"):
        q = queue()
        for key in order:
            check(q.add(key, "A&B", 9), "OK", order)
        check(q.add("low", "A&B", 0), "OK", order)
        check(q.take("A&amp;B", "z"), ("EMPTY", None), order)
        check(q.take("A&B", "z"), ("OK", order[0]), order)
        check(q.finish("z", "retry"), "OK", order)
        q.waiting("A&B").clear()
        check(q.waiting("A&B"), [*order[1:], order[0], "low"], order)
        for key in (*order[1:], order[0]):
            check(q.take("A&B", "next-" + key), ("OK", key), order)
        check(q.finish("z", "retry"), "OK", order)
        check(q.finish("z", "done"), "CLOSED", order)
        check(q.take("A&B", "z"), ("OK", order[0]), order)
        check(q.waiting("A&B"), ["low"], order)
        check(q.finish("next-" + order[0], "done"), "OK", order)
        for value in (True, False, -1, 10, 9.0, "9", None, [], {}):
            check(q.add("z", "A&B", value), "INVALID", order)
            check(q.finish("missing", value), "INVALID", order)
        check(queue().waiting("A&B"), [], order)


def sequences(queue, seed=16):
    rng = Random(seed)
    zones = ("A&B", "A&amp;B", "B")
    for run in range(100):
        q = queue()
        parcels, tickets, outcomes, entered = {}, {}, {}, {}

        def waiting(zone):
            keys = (k for k in entered if parcels[k][0] == zone)
            return sorted(keys, key=lambda k: (-parcels[k][1], entered[k]))

        for tick in range(100):
            key = str(rng.randrange(12))
            zone = rng.choice(zones)
            action = rng.choice(("add", "take", "finish"))
            if action == "add":
                rank = rng.choice((0, 1, 1, 2, 9))
                expected = "OK"
                if key not in parcels:
                    parcels[key] = zone, rank
                    entered[key] = tick
                elif parcels[key] != (zone, rank):
                    expected = "CONFLICT"
                actual = q.add(key, zone, rank)
            elif action == "take":
                if key in tickets:
                    original, parcel = tickets[key]
                    expected = ("OK", parcel) if original == zone else ("CONFLICT", None)
                elif options := waiting(zone):
                    parcel = options[0]
                    del entered[parcel]
                    tickets[key] = zone, parcel
                    expected = "OK", parcel
                else:
                    expected = "EMPTY", None
                actual = q.take(zone, key)
            else:
                outcome = rng.choice(("done", "retry", "retry"))
                if key not in tickets:
                    expected = "MISSING"
                elif key in outcomes:
                    expected = "OK" if outcomes[key] == outcome else "CLOSED"
                else:
                    expected = "OK"
                    outcomes[key] = outcome
                    if outcome == "retry":
                        entered[tickets[key][1]] = tick
                actual = q.finish(key, outcome)
            check(actual, expected, (seed, run, tick, action))
            for name in zones:
                check(q.waiting(name), waiting(name), (seed, run, tick, name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    args = parser.parse_args()
    spec = spec_from_file_location("delivery", args.clone / "dispatch.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    boundaries(module.Queue)
    sequences(module.Queue)
    print("6 orderings and 10000 operations verified")
