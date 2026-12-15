# Room booking library

Python 3.12 standard library. Run the supplied checks with
`python3 -B -m unittest -v test_public`. No server or installation is needed.
Each new Calendar is empty. All calls are sequential. All identifiers are
nonempty strings. Only the following methods and return values are public.

* reserve(key, room, start, end) accepts only integer minutes, not booleans,
  with 0 <= start < end <= 1440. Invalid minutes return INVALID.
* A new key reserves [start, end) in that room and returns OK. Overlap with
  an active reservation in that room returns BUSY. An end equal to the next
  start is not overlap. Different rooms do not interfere.
* After minute validation, check key history before occupancy. Requests with
  the original successful arguments return OK without further mutation.
  Reusing a successful key with different arguments returns CONFLICT.
  Failed attempts never consume a key.
* cancel(key) removes an active reservation and returns OK. Repeating the
  cancellation returns OK. An unknown key returns MISSING. A cancelled key
  retains its successful argument history. Replaying it never reopens it.
* active(room) returns the sorted list of active keys for that room.
