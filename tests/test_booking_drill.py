import importlib.util
import tempfile
import unittest
from pathlib import Path

from drills.booking.prepare import build
from drills.booking.verify_delivery import verify


def load_calendar(folder, control):
    build(folder, control)
    spec = importlib.util.spec_from_file_location("booking", folder / "booking.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Calendar


class CalibrationTest(unittest.TestCase):
    def test_delivery_oracle(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(AssertionError):
                verify(load_calendar(Path(root) / "baseline", False))
            self.assertEqual(verify(load_calendar(Path(root) / "control", True)), 10000)

    def test_isolated_probes(self):
        with tempfile.TemporaryDirectory() as root:
            for control in (False, True):
                with self.subTest(control=control):
                    calendar = load_calendar(Path(root) / str(control), control)
                    self.assertEqual(calendar().reserve("x", "a", False, 20),
                                     "INVALID" if control else "OK")
                    c = calendar()
                    self.assertEqual(c.reserve("x", "a", 0, 20), "OK")
                    self.assertEqual(c.reserve("x", "b", 0, 20),
                                     "CONFLICT" if control else "OK")
                    self.assertEqual(c.reserve("y", "a", 20, 30),
                                     "OK" if control else "BUSY")

    def test_replay_after_cancel(self):
        with tempfile.TemporaryDirectory() as root:
            for control in (False, True):
                c = load_calendar(Path(root) / str(control), control)()
                self.assertEqual(c.reserve("z", "a", 0, 1440), "OK")
                self.assertEqual(c.cancel("z"), "OK")
                self.assertEqual(c.reserve("z", "a", 0, 1440), "OK")
                self.assertEqual(c.active("a"), [])
