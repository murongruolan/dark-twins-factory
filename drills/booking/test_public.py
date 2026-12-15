import unittest

from booking import Calendar


class Smoke(unittest.TestCase):
    def test_book(self):
        c = Calendar()
        self.assertEqual(c.reserve("a", "west", 20, 40), "OK")
        self.assertEqual(c.active("west"), ["a"])

    def test_busy(self):
        c = Calendar()
        c.reserve("a", "west", 20, 40)
        self.assertEqual(c.reserve("b", "west", 30, 60), "BUSY")

    def test_cancel(self):
        c = Calendar()
        c.reserve("a", "west", 20, 40)
        self.assertEqual(c.cancel("a"), "OK")
        self.assertEqual(c.active("west"), [])

    def test_invalid(self):
        self.assertEqual(Calendar().reserve("a", "east", 5, 5), "INVALID")
