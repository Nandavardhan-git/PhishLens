from prospective import record, read_log, evaluate
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from contextlib import redirect_stdout
from io import StringIO


class StudyTest(TestCase):
    def test_log(self):
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            p = Path(d) / "study.jsonl"
            record(p, ["https://example.org/?private=YES"] * 2)
            self.assertEqual(len(read_log(p)), 1)
            self.assertNotIn("private", p.read_text())

    def test_time(self):
        rows = {
            k: dict(score=s, scored_at="2020-01-01T03:00:00Z")
            for k, s in enumerate([0.8, 0.2, 0.9, 0.7, 0.9, 0.05])
        }
        labels = [
            dict(
                id=k,
                label="phishing" if k < 4 else "benign",
                verified_at="2020-01-02T03:00:00Z",
                first_listed_at=t,
            )
            for k, t in enumerate(
                [
                    "2020-01-01T04:00:00Z",
                    "2020-01-01T05:00:00Z",
                    "2020-01-01T01:00:00Z",
                    "",
                    "",
                ]
            )
        ]
        r = evaluate(rows, labels)
        self.assertEqual(
            (
                r["pending"],
                r["false_alarms"],
                r["phishing_without_feed_time"],
                r["phishing_already_listed"],
            ),
            (1, 1, 1, 1),
        )
        self.assertEqual((r["prelisting_recall"], r["median_lead_hours"]), (0.5, 1.0))
        with self.assertRaises(ValueError):
            evaluate(rows, labels * 2)
        labels[0]["verified_at"] = "2019-01-01T04:00:00Z"
        with self.assertRaises(ValueError):
            evaluate(rows, labels)

    def test_no_known_times(self):
        self.assertIsNone(evaluate({}, [])["prelisting_recall"])
