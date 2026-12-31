"""Controlled changes to inert HTML exercise rules. No websites are contacted."""

from unittest import TestCase
from unittest.mock import patch
from context_checks import check_destination, expected_host
from page_analysis import analyze_page, inspect_page
from predictor import predict
from server import scan, RequestBody
from json import dumps

URL = "https://example.org/community/library/opening-hours.html"


def form(domain):
    return f'<form action="https://{domain}/" method="post"><input type="password" disabled></form>'


class ContextTests(TestCase):
    def test_boundary(self):
        for url, wanted, expected in [
            ("https://dept.example.org", "example.org", True),
            ("https://example.org.evil.test", "example.org", False),
            ("https://nample.org", "ample.org", False),
            ("https://alice.github.io", "bob.github.io", False),
            ("https://xn--bcher-kva.de", "bücher.de", True),
        ]:
            r = check_destination(predict(url), expected_host(wanted))
            self.assertEqual(r["destination"]["address"], expected)

    def test_expected_is_domain(self):
        for s in [
            "https://example.org",
            "example.org:9",
            "github.io",
            "co.uk",
            "hi@example.org",
            "example.org/abc",
            "10.0.0.1",
        ]:
            with self.assertRaises(ValueError):
                expected_host(s)

    def test_expected_never_reduces_warning(self):
        matched = inspect_page(URL, form("elsewhere.invalid"), expected="example.org")
        self.assertTrue(matched["destination"]["address"])
        self.assertFalse(matched["destination"]["sensitiveForms"])
        self.assertEqual(matched["level"], "High risk")
        self.assertNotIn("elsewhere.invalid", dumps(matched))

    def test_redirect(self):
        r = predict(URL)
        r["page"] = analyze_page(URL, "<p>Test</p>")
        r["page"]["hops"] = ["example.org", "elsewhere.invalid", "example.org"]
        self.assertFalse(
            check_destination(r, "example.org")["destination"]["redirects"]
        )

    def test_changed_receiver_at_constant_counts(self):
        now = form("two.example.org")
        old = form("one.example.org")
        r = analyze_page(URL, now, old)
        self.assertEqual(r["level"], "Review")
        self.assertEqual(
            r["changes"], dict(counts={}, newReceivers=1, removedReceivers=1)
        )
        self.assertEqual(analyze_page(URL, now, now)["level"], "Low risk")

    def test_new_input(self):
        s = analyze_page(URL, form("example.org"), "<p>Old private text</p>")
        self.assertEqual(s["changes"]["counts"]["Sensitive fields"], [0, 1])
        self.assertNotIn("Old private text", dumps(s))
        self.assertEqual(s["level"], "Review")

    def test_incomplete_comparison(self):
        s = analyze_page(URL, "<main>Content</main>", "no elements")
        self.assertIn("comparisonError", s)
        self.assertEqual(s["level"], "Review")

    def test_deduplication(self):
        with patch("server.predict", wraps=predict) as predict_fn:
            r = scan(RequestBody(urls=[URL, URL]))
            self.assertEqual(len(r), 2)
            self.assertEqual(predict_fn.call_count, 1)
            scan(RequestBody(urls=[URL]))
            self.assertEqual(predict_fn.call_count, 2)

    def test_missing_scheme(self):
        self.assertEqual(
            predict(URL)["probability"], predict(URL.split("://")[1])["probability"]
        )
