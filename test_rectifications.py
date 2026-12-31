"""Regression tests for 2.1 inspection coverage, bounded admission and UI contract."""

import asyncio
import threading
import unittest

try:
    from fastapi.testclient import TestClient
except (ModuleNotFoundError, RuntimeError):
    TestClient = None
from page_analysis import analyze_page, inspect_page, incomplete_page
from page_queue import PageQueue, PageAdmissionError
from server import app

URL = "https://example.org/community/library/opening-hours.html"


class InspectionRegression(unittest.TestCase):
    def test_challenge_partial(self):
        r = inspect_page(URL, "<title>Just a moment</title><p>Verify you are human</p>")
        self.assertEqual(r["page"]["status"], "partial")
        self.assertEqual(r["verdict"], "Incomplete")
        self.assertTrue(r["page"]["coverageReasons"])

    def test_script_only_partial(self):
        r = inspect_page(URL, "<script>window.example = 1;</script>")
        self.assertEqual(r["page"]["status"], "partial")
        self.assertEqual(r["verdict"], "Incomplete")

    def test_srcdoc_partial_keeps_findings(self):
        r = inspect_page(URL, '<iframe srcdoc="&lt;main&gt;Content&lt;/main&gt;"></iframe><form method="post" action="https://elsewhere.invalid"><input type="password"></form>')
        self.assertEqual(r["page"]["status"], "partial")
        self.assertEqual(r["verdict"], "High risk")

    def test_route_changes_on_same_host(self):
        before = '<form action="/first" method="post"><input type="password"></form>'
        after = '<form action="/second" method="post"><input type="password"></form>'
        r = inspect_page(URL, after, before)
        self.assertEqual(r["page"]["changes"]["newReceivers"], 0)
        self.assertEqual(r["page"]["changes"]["newRoutes"], 1)
        self.assertEqual(r["page"]["changes"]["removedRoutes"], 1)
        self.assertEqual(r["level"], "Review")
        self.assertNotIn("_receiver_routes", r["page"])

    def test_query_only_change_not_retained(self):
        old = '<form method="post" action="/auth?private=one"><input type="password"></form>'
        new = '<form method="post" action="/auth?private=two"><input type="password"></form>'
        r = inspect_page(URL, new, old)
        self.assertNotIn("newRoutes", r["page"]["changes"])
        self.assertEqual(r["level"], "Low risk")
        self.assertNotIn("private", str(r["page"]))

    def test_associated_field(self):
        r = analyze_page(URL, '<form id="q" method="post" action="https://elsewhere.invalid"></form><textarea form="q"></textarea>')
        self.assertEqual(r["level"], "Review")

    def test_autocomplete_spaces(self):
        r = analyze_page(URL, '<form method="post" action="https://elsewhere.invalid"><input autocomplete="section-a one-time-code "></form>')
        self.assertEqual(r["level"], "High risk")

    def test_unavailable_high_preserved(self):
        url = "https://verify-account-login.example/signin"
        r = incomplete_page(url, "live", "Busy", None, "queue_full", 3)
        self.assertEqual(r["verdict"], "High risk")
        self.assertTrue(r["page"]["retryable"])
        self.assertEqual(r["page"]["retryAfterSeconds"], 3)

    @unittest.skipIf(TestClient is None, "Install requirements-test.txt for HTTP API tests")
    def test_health_reports_capacity_and_scan_limits(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/health").json()["pageQueue"]["capacity"], 4)
            self.assertEqual(client.post("/api/scan", json={"urls": []}).status_code, 422)
            self.assertEqual(client.post("/api/scan", json={"urls": [URL] * 51}).status_code, 422)
            result = client.post("/api/page", json={"url": URL, "mode": "snapshot", "html": "<h1>Library</h1>"}).json()
            self.assertEqual(result["verdict"], "Low risk")


class QueueRegression(unittest.IsolatedAsyncioTestCase):
    async def test_bounded_waiting_and_recovery(self):
        q = PageQueue(workers=1, max_waiting=1, wait_timeout=.8)
        gate = threading.Event()
        def blocking():
            gate.wait(2)
            return "completed"
        try:
            first = asyncio.create_task(q.run(blocking))
            while q.active == 0:
                await asyncio.sleep(.005)
            second = asyncio.create_task(q.run(lambda: "queued"))
            while q.pending < 2:
                await asyncio.sleep(.005)
            with self.assertRaises(PageAdmissionError) as exc:
                await q.run(lambda: None)
            self.assertEqual(exc.exception.reason, "queue_full")
            gate.set()
            self.assertEqual(await first, "completed")
            self.assertEqual(await second, "queued")
            self.assertEqual(q.status()["active"], 0)
            self.assertEqual(q.status()["waiting"], 0)
            self.assertEqual(q.status()["rejected"], 1)
        finally:
            gate.set()
            q.close()

    async def test_timeout_and_recovery(self):
        q = PageQueue(workers=1, max_waiting=1, wait_timeout=.03)
        gate = threading.Event()
        try:
            start = asyncio.create_task(q.run(lambda: gate.wait(2)))
            while q.active == 0:
                await asyncio.sleep(.005)
            with self.assertRaises(PageAdmissionError) as err:
                await q.run(lambda: None)
            self.assertEqual(err.exception.reason, "queue_timeout")
            gate.set()
            await start
            self.assertEqual(await q.run(lambda: 42), 42)
        finally:
            gate.set()
            q.close()

    async def test_cancelled_client_keeps_live_worker(self):
        q = PageQueue(workers=1, max_waiting=0, wait_timeout=.1)
        gate = threading.Event()
        try:
            task = asyncio.create_task(q.run(lambda: gate.wait(2)))
            while q.active == 0:
                await asyncio.sleep(.005)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(q.active, 1)
            with self.assertRaises(PageAdmissionError):
                await q.run(lambda: None)
            gate.set()
            while q.active:
                await asyncio.sleep(.005)
            self.assertEqual(q.pending, 0)
            self.assertEqual(await q.run(lambda: 42), 42)
        finally:
            gate.set()
            q.close()
