"""Run with python server.py from an unpacked release."""

import os
from contextlib import asynccontextmanager
from context_checks import check_destination, expected_host
from pathlib import Path

LIVE = os.getenv("PHISHLENS_LIVE", "0") == "1"
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from prepare_model import prepare
prepare()
from rank_context import predict
from page_analysis import inspect_page, incomplete_page
from page_queue import PageQueue, PageAdmissionError
from starlette.concurrency import run_in_threadpool
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parent
@asynccontextmanager
async def lifespan(app):
    app.state.page_queue = PageQueue(workers=4, max_waiting=48, wait_timeout=10)
    try:
        yield
    finally:
        app.state.page_queue.close()


app = FastAPI(
    title="PhishLens", docs_url=None, redoc_url=None, openapi_url=None,
    lifespan=lifespan,
)


# Some ASGI adapters do not run lifespan events.
def queue():
    if not hasattr(app.state, "page_queue"):
        app.state.page_queue = PageQueue(workers=4, max_waiting=48, wait_timeout=10)
    return app.state.page_queue


class RequestBody(BaseModel):
    expected: str | None = Field(default=None, max_length=255)
    urls: list[str] = Field(min_length=1, max_length=50)


@app.middleware("http")
async def headers(request, call_next):
    if request.method == "POST" and (
        not request.headers.get("content-length", "").isdigit()
        or int(request.headers["content-length"]) > 1048576
    ):
        from fastapi.responses import JSONResponse

        return JSONResponse({"error": "Request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'"
    )
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/scan")
def scan(body: RequestBody):
    data = []
    cache = {}
    for u in body.urls:
        try:
            if u not in cache:
                cache[u] = check_destination(predict(u), expected_host(body.expected))
            data.append(cache[u])
        except ValueError as e:
            data.append(
                dict(
                    error=str(e),
                    level="Invalid",
                    timestamp=datetime.now(timezone.utc).isoformat(),
                )
            )
    return data


class PageRequest(BaseModel):
    expected: str | None = Field(default=None, max_length=255)
    baseline: str | None = Field(default=None, max_length=250000)
    url: str = Field(max_length=4096)
    mode: str
    html: str | None = Field(default=None, max_length=250000)


@app.post("/api/page")
async def page(body: PageRequest):
    if body.mode not in ("live", "snapshot") or (body.mode == "live") != (
        body.html is None
    ):
        raise HTTPException(422, "Choose a live website or provide HTML.")
    if body.mode == "live" and not LIVE:
        raise HTTPException(403, "Live inspection is disabled. Choose saved HTML.")
    if body.mode == "live" and body.baseline is not None:
        raise HTTPException(422, "Choose saved HTML to compare two snapshots.")
    try:
        expected = expected_host(body.expected)
        try:
            return await queue().run(
                inspect_page, body.url, body.html, body.baseline, expected
            )
        except PageAdmissionError as exc:
            return await run_in_threadpool(
                incomplete_page, body.url, body.mode, str(exc), expected,
                exc.reason, exc.retry_after,
            )
    except ValueError as e:
        return dict(
            error=str(e),
            level="Invalid",
            timestamp=datetime.now(timezone.utc).isoformat(),
        )


@app.get("/api/health")
async def health():
    return {"status": "ready", "live": LIVE, "appRelease": "2.2", "pageQueue": queue().status()}


@app.get("/api/evaluation")
def evaluation():
    import json

    study = json.loads((ROOT / "artifacts/evaluation.json").read_text())
    comp = ROOT / "artifacts/comparison.json"
    evidence = json.loads(comp.read_text()) if comp.exists() else {}
    valid = (
        evidence.get("testHash") == study["splitHashes"][-1]
        and evidence.get("models", {})
        .get("PhishLens", {})
        .get("slices", {})
        .get("All URLs", {})
        .get("matrix")
        == study["models"][0]["matrix"]
    )
    return {
        **study,
        "live": LIVE,
        "latency": json.loads((ROOT / "artifacts/latency.json").read_text())
        if (ROOT / "artifacts/latency.json").is_file()
        else None,
        "comparison": evidence if valid else None,
        "releaseVerification": json.loads((ROOT / "artifacts/release-verification.json").read_text())
        if (ROOT / "artifacts/release-verification.json").is_file()
        else None,
        "featureAudit": json.loads((ROOT / "artifacts/audit.json").read_text()),
        "rankStudy": json.loads((ROOT / "artifacts/rank-study.json").read_text()),
        "bundle": False,
    }


# A fixed, read-only demonstration. No user-supplied URL or HTML is accepted.
from functools import lru_cache
import time

@lru_cache(maxsize=1)
def demo_report(interval):
    urls = scan(RequestBody(urls=["https://www.google.com/", "https://www.amazon.com/", "https://www.amazon.in/", "invalid"]))
    clean = "<main><h1>Library</h1><p>Hours and contact information</p></main>"
    changed = clean + '<form method="post" action="https://elsewhere.invalid/"><input type="password" disabled></form>'
    result = inspect_page("https://example.org/", changed, clean, "example.org")
    page_data = result["page"]
    summary = dict(status=page_data["status"], verdict=result["verdict"],
                   changed=bool(page_data.get("changes")), preview=bool(page_data.get("preview")),
                   receiverMismatch=result["destination"].get("sensitiveForms") is False,
                   reason=page_data.get("reason"))
    live = inspect_page("https://example.com/")["page"] if LIVE else {"status":"disabled"}
    return dict(homepages=[dict(host=r["host"], score=r["screeningScore"], guidance=r["level"],
                                inputs=len(r["features"])) for r in urls[:3]],
                invalid=urls[-1]["level"], snapshot=summary,
                exampleCom=dict(status=live["status"],reason=live.get("reason"),
                                elements=live.get("counts",{}).get("HTML elements")))

@app.get("/api/demo")
def demo():
    return demo_report(int(time.monotonic()//300))


if not os.getenv("PHISHLENS_API_ONLY"):
    app.mount("/", StaticFiles(directory=ROOT / "dist", html=True), name="site")
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "3000")),
        access_log=False,
    )
