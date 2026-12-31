import hashlib
import json
import math
import unittest
from unittest.mock import patch
from predictor import predict, ARTIFACTS
from features import parse, NAMES


class ScannerTests(unittest.TestCase):
    def test_invalid(self):
        for value in (
            "",
            "javascript:void(0)",
            "ftp://example.com",
            "https://",
            "http://exa mple.org",
            "https://example..org",
            "localhost",
            "http://999.123.1.1",
            "https://example.com:99999",
            "https://example.com/%gg",
            "https://[::1]foo",
            "https://-broken.org",
            "a" * 4097,
        ):
            with self.subTest(value=value[:70]), self.assertRaises(ValueError):
                predict(value)

    def test_normalization(self):
        self.assertEqual(
            predict("https://www.example.org/")["features"],
            predict("example.org")["features"],
        )
        self.assertEqual(
            parse("https://a.b.example.co.uk/")[2:5], ("example.co.uk", "example", 2)
        )
        self.assertEqual(
            predict("https://bücher.example")["host"], "xn--bcher-kva.example"
        )

    def test_extra_checks(self):
        self.assertEqual(predict("http://example.org")["level"], "Review")
        self.assertEqual(predict("https://www.python.org/")["level"], "Low risk")
        self.assertEqual(
            predict("https://verify-account-login.example/signin")["level"], "High risk"
        )
        self.assertEqual(
            predict("https://accounts.example.org@secure-check.example/verify")["host"],
            "secure-check.example",
        )
        self.assertEqual(
            predict("http://192.0.2.10/login")["features"]["IP address"], 1
        )
        self.assertEqual(predict("https://[2001:db8::1]")["features"]["IP address"], 1)
        self.assertEqual(
            predict("https://example.org/?next=https%3A%2F%2Fexample.net")["features"][
                "Extra URL schemes"
            ],
            1,
        )

    def test_offline(self):
        with (
            patch("socket.getaddrinfo", side_effect=AssertionError),
            patch("socket.socket.connect", side_effect=AssertionError),
        ):
            predict("https://offline-check.invalid/test")

    def test_path_explanation(self):
        r = predict("https://docs.example.com")
        self.assertEqual(len(r["features"]), 55)
        self.assertEqual(list(r["features"]), NAMES)
        self.assertAlmostEqual(
            r["probability"],
            1 / (1 + math.exp(-r["base"] - sum(r["contributions"].values()))),
        )

    def test_study(self):
        d = json.loads((ARTIFACTS / "evaluation.json").read_text())
        self.assertEqual(
            hashlib.sha256((ARTIFACTS.parent / "features.py").read_bytes()).hexdigest(),
            d["featureHash"],
        )
        self.assertEqual(d["winner"], max(d["validation"], key=d["validation"].get))
        self.assertEqual(d["exportChecks"], 20000)
        self.assertEqual(d["overlap"], 0)
        self.assertEqual(d["features"], NAMES)
        for name, checksum in d["codeHashes"].items():
            self.assertEqual(
                hashlib.sha256((ARTIFACTS.parent / name).read_bytes()).hexdigest(),
                checksum,
            )
        a = d["audit"]
        self.assertEqual(
            a["raw"],
            sum(
                a[k]
                for k in [
                    "invalid",
                    "excluded",
                    "conflictingRows",
                    "duplicates",
                    "clean",
                ]
            ),
        )
        for m in d["models"]:
            a, b, c, e = m["matrix"]
            self.assertEqual(a + b + c + e, d["counts"][3])
            self.assertAlmostEqual(
                a / (2 * a + b + c) + e / (2 * e + b + c), m["metrics"][2]
            )


if __name__ == "__main__":
    unittest.main()
