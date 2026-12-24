import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from asr.audio import resample
from asr.engine import apply_corrections


class ASRLogicTests(unittest.TestCase):
    def test_corrections_are_deterministic(self):
        self.assertEqual(
            apply_corrections("GPT six point three", {"six point three": "6.3"}),
            "GPT 6.3",
        )

    def test_resample_returns_float32(self):
        source = np.zeros(16_000, dtype=np.float64)
        converted = resample(source, 16_000, 8_000)
        self.assertEqual(converted.dtype, np.float32)
        self.assertEqual(len(converted), 8_000)

    def test_json_output_round_trip(self):
        payload = {"language": "English", "text": "Ready to review."}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(json.loads(path.read_text())["language"], "English")


if __name__ == "__main__":
    unittest.main()
