# PhishLens 2.1 — rectification release
**24 December 2026**  
**Application release:** 2.1 · **Frozen URL classifier:** PhishLens 2.0

## Installation
Extract the complete ZIP. Open a terminal in the PhishLens folder.

```bash
docker compose up -d --build
```

Open http://127.0.0.1:3000/ once ready. Live retrieval defaults to off; Saved HTML
and URL analysis work locally. Alternatively use the original Python launcher
`python start.py`. The React interface is already built into dist/.

The public Site in the previous account remains unchanged: the current account
has no editor/owner access to it, and the ZIP does not contain that Site's
browser-side JavaScript model runtime or Cloudflare Worker source. This is an
updated **local Docker/Python/React package**, not a new live deployment.

## Changes actually implemented
- Four dedicated HTML inspection workers with a 32-request bounded waiting
  queue and 10-second queue deadline. URL analysis no longer shares the
  page-inspection worker pool. Overload returns a retryable incomplete report
  retaining the original URL result. A disconnected client does not release
  a still-running worker prematurely.
- A public-to-the-local-app health endpoint exposes aggregate queue counters
  (no URL or markup data). Completed worker jobs are not necessarily completed
  page inspections; the per-report status distinguishes outcomes.
- Distinct complete, partial and unavailable HTML coverage. Script-only
  white pages, access challenges and embedded srcdoc documents no longer
  appear as fully inspected. High-risk evidence survives partial coverage.
- Additional sensitive form route change detection even when its recipient
  hostname is unchanged; route changes use temporary fingerprints of
  scheme/host/port/path, excluding query, fragment and credentials. Only
  counts leave the analyzer. Improvements to external form ownership,
  textarea/select ownership, and autocomplete parsing.
- Clearer UI: model score is explicitly statistical rather than proof;
  binary classifier prediction is distinguished from three-band guidance;
  incomplete/partial statuses and retry information are prominent.
- Scanner connectivity and evaluation attachment loading are independent.
  UI indicates queued/scanning work, applies bounded client request timeouts,
  and includes accessible pressed states for metric buttons.
- Added external cohort evaluation CLI for URL and sanitized HTML data:
  outputs URL hashes, source-specific metrics, PR-AUC, ROC AUC, Brier and ECE,
  paired URL-only versus combined guidance, and incomplete coverage.
- Added 13 regression tests and reproducible research scripts. The original
  27 tests still pass. New total: 40 of 40 with pinned runtime packages and
  optional test/study dependencies.
- Rebuilt React/Vite dist files and kept all existing branding/functionality.

## Actual verified concurrency results
Runtime-lock.txt packages installed, including lxml 6.2.1, Python 3.12.16,
single local Uvicorn worker, controlled static HTML, loopback only. Each
burst used fresh HTTP client connections. No public service or third-party
website was load-tested.

| Test | Completed | P95 latency | Elapsed |
|---|---:|---:|---:|
| 20 saved HTML | 20/20 | 3,953 ms | 4.13 s |
| 40 saved HTML | 36/40 | 5,590 ms | 5.93 s |
| 121 URL | 121/121 | 576 ms | 0.64 s |
| 200 URL | 200/200 | 1,153 ms | 1.31 s |
| Mixed: 20 saved HTML | 20/20 | 3,917 ms | same mixed burst |
| Mixed: 200 URL | 200/200 | 2,165 ms | same mixed burst |

The 20-request HTML burst improved from 6/20 inspected in the previous audit
to 20/20. Latency increases because requests queue instead of failing fast.
At 40 requests, the queue intentionally accepts only 36 concurrent requests
(4 active + 32 waiting); 4 safely return incomplete/retryable. These are
small local fixtures, not sustained or hosted live-page capacity tests.

## Original classifier reproduction
Recovered both dataset archives and confirmed their exact original hashes.
Reconstructed the domain-disjoint 72k/10k/10k/20k splits. All four split
fingerprints match the original study. Independently rescored the 20,000 test
URLs and exactly reproduced the original confusion matrix:
TN 8587, FP 1413, FN 2408, TP 7592. Macro F1 = 80.8476%; recall = 75.92%.
The original model and evaluation file are byte-for-byte unchanged.

## False-positive mitigation experiments, not promoted
We deliberately did not modify the classifier based on four known false
positives or introduce an unsafe hardcoded domain whitelist.

### A: Hard-benign weighting
Defined challenging benign records by path length >=10, sensitive terms
or a nonempty query; reweighted only training records, using original validation
for selection and original calibration for calibration.
The selected weight-2.0 candidate on the held-out test:
- Hard benign FPR improved from 16.24% to 12.57%.
- Phishing recall improved from 75.92% to 77.54%.
- Macro F1 went from 80.85% to 80.98%.
- Overall benign FPR worsened from 14.13% to 15.54%.
- Python/MDN docs still high risk, and Google and GitHub became binary phishing.
Candidate rejected for release.

### B: Publisher-listed documentation path augmentation
Fetched public official sitemap files (not their listed destinations).
Used 1,506 additional publisher-listed URL strings from 11 training-bucket
domains and a separate 212-URL validation set from 2 different validation
domains. No test bucket was fetched for this supplementary study, and the
previous audit's official URLs were not used as new training examples.
Publisher listing is an approximate benign label; it does not establish
page safety. The validation set contains only two publisher domains, so the
measured improvement is not a robust field estimate.

Selected candidate:
- Supplemental publisher validation false-positive rate decreased from
  93.40% to 72.17% (21.23 percentage points).
- Original held-out macro F1: 80.84% versus 80.85% (essentially unchanged).
- Original held-out recall: 76.67% versus 75.92%.
- Original held-out false-positive rate: 14.93% versus 14.13%.
- MDN reduced from 91.28% to 83.76%, and Python docs from 92.59% to 91.22%,
  but both remained high risk. Microsoft worsened; Apple slightly improved.
  GitHub became a binary false positive.
Candidate rejected for release.

Both studies produced meaningful research evidence but did not meet the
practical goal of reducing overall false alarms and the specific serious
false positives. The published/released 2.0 weights are therefore retained.
Do not claim the false-positive problem is resolved. To achieve that goal,
collect a substantially larger, diverse and independently labeled corpus
of difficult legitimate websites, include new phishing samples, and validate
on disjoint domains, sources, times and campaigns. Retrain and recalibrate
only after pre-registering acceptance criteria.

## Remaining work
- Obtain the previous account's Site edit access/source to port these changes
  to the separately hosted browser/Worker implementation.
- Complete an independently labeled real-world HTML snapshot evaluation;
  controlled software tests validate rules, not end-to-end phishing accuracy.
- Collect prospective pre-listing timestamps before claiming measured
  zero-day performance; the existing prospective.py supports this study.
- Perform mobile, keyboard, and visual browser QA on the updated local UI
  and verify release deployment. Vite compiled and API/static assets were
  tested locally; Docker itself and changed UI in a live browser were not
  exercised in this environment.
