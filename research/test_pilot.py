import io
import unittest
from pilot import evaluate, FIELDS


class PilotTests(unittest.TestCase):
    header = ",".join(FIELDS)+"\n"
    row = "p1,yes,recorded,2,4,3,3,3,5,3,3,1,1,1,0,1,1\n"

    def test_weighting(self):
        result = evaluate(io.StringIO(self.header+self.row))
        self.assertAlmostEqual(result["equal_mse"], 1/9)
        self.assertLess(result["mse_change"], 0)
        self.assertEqual(result["mean_absolute_reviewer_gap"], 2)

    def test_fallback(self):
        r = evaluate(io.StringIO(self.header+self.row[:-12]+"0,0,0,0,0,0\n"))
        self.assertEqual(r["equal_fallback_count"], 1)
        self.assertAlmostEqual(r["mse_change"], 0)

    def test_invalid(self):
        for line in ["", self.row*2, self.row.replace("yes","no"),
                     self.row.replace("recorded","synthetic"), self.row.replace("2","nan"),
                     self.row.replace("2","6"), self.row[:-2]+"2\n", "p1"]:
            with self.subTest(line=line), self.assertRaises(ValueError):
                evaluate(io.StringIO(self.header+line))
