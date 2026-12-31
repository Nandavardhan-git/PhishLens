"""Deterministic page checks and HTTP boundary tests. No network calls."""

import json
import unittest
from unittest.mock import patch
from page_analysis import analyze_page, inspect_page, PageError
from page_fetch import target, fetch, request_once, LIMIT

URL = "https://example.org/"


class PageTests(unittest.TestCase):
    def test_snapshot_is_passive(self):
        with (
            patch("socket.getaddrinfo", side_effect=AssertionError),
            patch("socket.socket.connect", side_effect=AssertionError),
        ):
            r = analyze_page(
                URL,
                '<main><h1>Hi</h1><script src="//example.net/a.js"></script><img src="/pic"><a href="/contact">Contact</a></main>',
            )
        self.assertEqual(r["level"], "Low risk")
        self.assertEqual(r["counts"]["Off-site scripts"], 1)
        self.assertEqual(r["counts"]["Links"], 1)

    def test_combination(self):
        pair = "https://example.org/community/library/opening-hours.html"
        first = inspect_page(pair, "<p>Reading room</p>")
        second = inspect_page(
            pair,
            '<form method="post" action="https://elsewhere.invalid/"><input type="password" disabled></form>',
        )
        self.assertEqual(first["probability"], second["probability"])
        self.assertEqual(first["level"], "Low risk")
        self.assertEqual(second["level"], "High risk")
        self.assertEqual(second["page"]["counts"]["Sensitive fields"], 1)

    def test_relative_targets_and_form_overrides(self):
        for markup in [
            '<base href="https://example.net/"><form method="post" action="./sign-in"><input type="password"></form>',
            '<form method="post" id="login"></form><input form="login" type="password"><button form="login" formaction="//example.net/"></button>',
        ]:
            self.assertEqual(analyze_page(URL, markup)["level"], "High risk")
        self.assertEqual(
            analyze_page(
                URL, '<form method="post" action="/auth"><input type="password"></form>'
            )["level"],
            "Low risk",
        )

    def test_mismatch_frame_refresh(self):
        p = analyze_page(
            URL,
            '<meta http-equiv="refresh" content="0; url=https://example.net"><a href="//example.net">example.org</a><iframe hidden src="//example.net/"></iframe>',
        )
        self.assertEqual(p["level"], "Review")
        self.assertEqual(p["counts"]["Hidden off-site frames"], 1)
        self.assertEqual(p["counts"]["Mismatched links"], 1)
        self.assertEqual(len(p["signals"]), 3)

    def test_unavailable(self):
        with self.assertRaises(PageError):
            analyze_page(URL, "Not HTML")
        p = inspect_page(URL, "")
        self.assertEqual(p["page"]["status"], "unavailable")
        self.assertNotEqual(p["level"], "Low risk")
        self.assertEqual(analyze_page(URL, "<script>1</script>")["level"], "Review")
        self.assertNotIn(
            "secret text", json.dumps(analyze_page(URL, "<p>secret text</p>"))
        )

    def test_preview(self):
        markup = '<title>Reading room</title><main><h1>Library</h1><form action="/submit"><input value="private" name="private" type="text"></form><script>secret</script><img src="https://foo.invalid/private"></main>'
        view = analyze_page(URL, markup)["preview"]
        self.assertEqual(view["title"], "Reading room")
        self.assertIn({"tag": "h1", "heading": "Library"}, view["blocks"])
        self.assertIn(
            {
                "tag": "form",
                "inputs": 1,
                "sensitive": False,
                "destination": "Same site",
            },
            view["blocks"],
        )
        self.assertNotRegex(json.dumps(view), "private|secret|foo.invalid|<script")

    def test_forbidden_targets(self):
        for u in [
            "https://127.0.0.1",
            "http://[::1]",
            "https://example.org:8443",
            "https://x@example.org",
            "http://name.local",
            "http://169.254.169.254/",
        ]:
            with self.assertRaises(PageError):
                target(u)
        with patch(
            "socket.getaddrinfo",
            return_value=[
                (2, 1, 6, "", ("93.184.216.34", 443)),
                (2, 1, 6, "", ("10.0.0.1", 443)),
            ],
        ):
            with self.assertRaises(PageError):
                target(URL)

    @patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))])
    def test_redirects(self, _):
        with patch(
            "page_fetch.request_once", return_value=("https://127.0.0.1/", None)
        ) as get:
            with self.assertRaises(PageError):
                fetch(URL)
            self.assertEqual(get.call_count, 1)
        with patch("page_fetch.request_once", return_value=("/loop", None)) as get:
            with self.assertRaises(PageError):
                fetch(URL)
            self.assertEqual(get.call_count, 4)
        with patch(
            "page_fetch.request_once",
            side_effect=[("//example.net/", None), (None, b"<p>Hi</p>")],
        ):
            p = analyze_page(URL, None)
            self.assertEqual(p["hops"], ["example.org", "example.net"])
            self.assertEqual(p["level"], "Review")

    @patch.dict("os.environ", {}, clear=True)
    @patch("page_fetch.urllib3.HTTPSConnectionPool")
    def test_guardrails(self, conn):
        resp = conn.return_value.request.return_value.__enter__.return_value
        resp.status = 200
        for headers in [
            {"Content-Type": "application/octet-stream"},
            {"Content-Type": "text/html", "Content-Encoding": "gzip"},
            {"Content-Type": "text/html"},
        ]:
            resp.headers = headers
            resp.read.return_value = b"x" * (LIMIT + 1)
            with self.assertRaises(PageError):
                request_once(URL, "example.org", "93.184.216.34")
        self.assertEqual(conn.call_args.args[0], "93.184.216.34")
        self.assertEqual(conn.call_args.kwargs["server_hostname"], "example.org")
        self.assertFalse(conn.return_value.request.call_args.kwargs["redirect"])
