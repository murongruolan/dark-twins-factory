# Parcel dispatch

Implement dispatch.py with a zero-argument Queue class, Python 3.12 standard
library only, in memory, no I/O. Each instance starts empty. Calls are sequential.
IDs and zones are nonempty strings. Match literally: "A&B" and "A&amp;B" differ.

* add(id, zone, priority): priority must be an integer from 0 through 9, excluding
  booleans. Otherwise return "INVALID" before any history check. A new ID joins
  the waiting list and returns "OK". Repeating its original valid arguments
  returns "OK" without changing state, even after completion. Other valid uses
  of that ID return "CONFLICT".
* waiting(zone) returns a fresh list of waiting IDs for that zone, higher
  priority first, ties in order of entry into the waiting list.
* take(zone, ticket) removes the first waiting parcel for that zone, assigns it
  to this ticket and returns ("OK", id). If none, return ("EMPTY", None) and
  do not consume the ticket. Check successful ticket history before availability:
  same ticket and zone always return the original result without mutation, even
  if the parcel is no longer assigned. Another zone returns ("CONFLICT", None).
  Tickets are nonempty strings in a separate namespace from parcel IDs.
* finish(ticket, outcome) accepts only "done" or "retry"; anything else returns
  "INVALID" first. Unknown ticket returns "MISSING". For an active ticket,
  "done" permanently completes the parcel, "retry" returns it to its zone at
  its original priority behind all current ties. Either returns "OK". Repeating
  the same completion returns "OK" without effect. The opposite returns "CLOSED".
  Completing an old ticket must never affect a later assignment of that parcel.
