class Calendar:
    def __init__(self):
        self.history = {}
        self.cancelled = set()

    def reserve(self, key, room, start, end):
        if not all(isinstance(x, int) for x in (start, end)) or not 0 <= start < end <= 1440:
            return "INVALID"
        request = room, start, end
        if key in self.history:
            return "OK" if self.history[key][1:] == request[1:] else "CONFLICT"
        for other in self.active(room):
            _, left, right = self.history[other]
            if start <= right and left < end:
                return "BUSY"
        self.history[key] = request
        return "OK"

    def cancel(self, key):
        if key not in self.history:
            return "MISSING"
        self.cancelled.add(key)
        return "OK"

    def active(self, room):
        return sorted(k for k, (r, _, _) in self.history.items()
                      if r == room and k not in self.cancelled)
