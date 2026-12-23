"""Standard-library checks. No models, servers or real recordings required."""
from pathlib import Path
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from benchmark_asr import validate_split


class InventoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.rows = []
        for i, split in enumerate(("train", "test")):
            name = split + ".wav"
            with wave.open(str(self.base / name), "wb") as audio:
                audio.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                audio.writeframes(bytes([i, 0]) * 160)
            self.rows.append(dict(split=split, speaker=str(i), audio=name, reference="test", consent=True))

    def test_distinct(self):
        validate_split(self.rows, self.base)

    def test_speaker_leakage(self):
        self.rows[1]["speaker"] = "0"
        with self.assertRaisesRegex(ValueError, "disjoint"):
            validate_split(self.rows, self.base)

    def test_audio_leakage(self):
        self.rows[1]["audio"] = "train.wav"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_split(self.rows, self.base)

    def test_missing_consent(self):
        self.rows[1]["consent"] = False
        with self.assertRaisesRegex(ValueError, "consent"):
            validate_split(self.rows, self.base)


if __name__ == "__main__":
    unittest.main()
