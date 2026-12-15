# Expiring stock holds

Build stock.py using Python 3.12 standard library, no I/O. Provide Ledger(stock)
where stock is a dictionary of nonempty strings to nonnegative integers. Copy
the input. Instances are independent. Calls are sequential. IDs are nonempty
strings. Times are integer seconds >= 0. Never use the wall clock.

Methods: hold(now, key, items, until), commit(now, key), release(now, key),
available(now). Start at time zero. A call earlier than the last clock value
returns "STALE" with no effect. Otherwise advance the clock and expire every
live hold with until <= now BEFORE processing even a failing request.

* hold: items must be a nonempty dict of known product names to strictly positive
  integers, and until an integer with now < until. Reject booleans, floats and
  malformed input with "INVALID". Validate before checking history.
* An exact replay of a successful hold (same key, items and until, ignoring
  dictionary order and call time) returns "OK" with no stock effect, even after
  commit or release, provided validation still passes. A different valid request
  on that key returns "CONFLICT". Failed attempts never claim the key.
* A new hold reserves the entire basket and returns "OK", or returns "SHORT"
  with no partial reservation if any product is unavailable in sufficient quantity.
  Never retain caller-owned mutable data. Matching is exact: "A&B" and "A&amp;B"
  are different products.
* commit converts a live hold to a permanent sale; release restores its stock.
  Both return "OK" on success and on repeated identical completion. The opposite
  completion returns "CLOSED". For either method, an expired hold returns
  "EXPIRED" and an unknown key returns "MISSING".
* available returns a fresh dict including every initial product, even at zero,
  excluding both sold and held units. Expiry restores units exactly once.
