import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location("rated", Path(__file__).resolve().parents[1] / "rated_result.py")
rated = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rated)


def record(rates, seconds=30, status="measured"):
    return [{"status": status, "streams": 32, "measured_seconds": seconds,
             "windows": [{"seconds": seconds, "fps": rates}]}]


class RatedResultTests(unittest.TestCase):
    def test_strict_total_with_slow_stream(self):
        self.assertEqual(rated.evaluate(record([25] * 32))["status"], "fail")
        mixed = [24, 27] + [25] * 30
        self.assertEqual(rated.evaluate(record(mixed, status="fps_fail"))["status"], "pass")
        self.assertEqual(rated.evaluate(record([24] * 32))["status"], "fail")

    def test_invalid_measurement_cannot_pass(self):
        for stages in ([], record([50] * 31), record([50] * 31 + [0]),
                       record([50] * 32, seconds=29), record([50] * 32, status="error")):
            with self.subTest(stages=stages), self.assertRaises(ValueError):
                rated.evaluate(stages)
