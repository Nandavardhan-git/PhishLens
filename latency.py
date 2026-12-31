"""Measure the warm local JSON API. The samples are inert, synthetic and never fetched."""

from http.client import HTTPConnection
import json, time, os, platform
from statistics import median
from math import ceil


def measure(conn, route, payload, n):
    times = []
    encoded = json.dumps(payload)
    for i in range(n + 3):
        start = time.perf_counter()
        conn.request(
            "POST", "/api/" + route, encoded, {"Content-Type": "application/json"}
        )
        reply = conn.getresponse()
        data = json.loads(reply.read())
        elapsed = 1000 * (time.perf_counter() - start)
        if (
            reply.status != 200
            or (route == "scan" and any("error" in r for r in data))
            or (route == "page" and data.get("page", {}).get("status") != "inspected")
        ):
            raise RuntimeError("Invalid API response")
        if i >= 3:
            times.append(elapsed)
    return dict(
        samples=n,
        median_ms=round(median(times), 2),
        p95_ms=round(sorted(times)[ceil(0.95 * n) - 1], 2),
    )


if __name__ == "__main__":
    http = HTTPConnection("127.0.0.1", int(os.getenv("PORT", "3000")), timeout=25)
    urls = [
        f"https://dept{i}.example.org/library/resource-{i}?page={i + 1}"
        for i in range(50)
    ]
    result = dict(
        platform=platform.machine(),
        python=platform.python_version(),
        protocol="Warm localhost API. Three warmups, sequential requests, includes JSON parsing. Synthetic links only.",
        single=measure(http, "scan", dict(urls=urls[:1]), 120),
        distinct_batch=measure(http, "scan", dict(urls=urls), 25),
        repeated_batch=measure(http, "scan", dict(urls=[urls[0]] * len(urls)), 25),
        saved_html=measure(
            http,
            "page",
            dict(mode="snapshot", url=urls[0], html="<main><p>Library</p></main>"),
            20,
        ),
    )
    print(json.dumps(result, indent=2))
