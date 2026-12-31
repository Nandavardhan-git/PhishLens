# PhishLens 2.2 · URL screening and static page evidence

[Open the live scanner](https://phishlens-scan.vercel.app/#scan) · [Model insights](https://phishlens-scan.vercel.app/#model) · [Project review](https://phishlens-scan.vercel.app/#review) · [Server checks](https://phishlens-scan.vercel.app/api/demo)

PhishLens answers two questions. Does the address resemble phishing URLs in the training set? Does the page send sensitive information somewhere unexpected? The first check uses 55 inputs. The optional second check reads static HTML, compares snapshots and builds an inert preview. The two results stay visible when they disagree.

## Evaluation update · 31 December 2026

[Detailed evaluation](EVALUATION.md) · [Machine-readable results](artifacts/audit.json)

On 20,000 held-out URLs, screening precision was **84.38%**, recall **75.92%** and phishing F1 **79.93%** at 0.50. The scanner missed 2,408 phishing URLs. All 55 features matched the reference calculations. The forest uses 54 in splits. Executable and archive suffixes trigger a separate download warning. Model Insights now shows 20 metrics and feature coverage.


## Live deployment

The current demo runs on Vercel with a React frontend and Python FastAPI functions. Use the Vercel link above for review. The older ChatGPT-hosted copy is a separate deployment. Its QR code and results refer to an earlier build.

* Single and bulk scans send URL text to the API without opening the destination. Bulk accepts up to 50 entries. Live page mode fetches a public document with bounded redirects and a size limit. Saved HTML mode parses supplied content without visiting the site.
* Use only public examples. Avoid personal links, access tokens and private HTML. History is optional and browser-local. There is no account login or shared database. Do not treat the demo as a private security service.
* [Health](https://phishlens-scan.vercel.app/api/health) shows live-mode availability and per-instance queue counters. The fixed server checks run the model on familiar homepages, compare synthetic HTML and inspect example.com when enabled. Results may be reused for five minutes per instance. A blocked, incomplete or script-rendered page needs further review.
* The production release was uploaded directly from the checked-out source. Automatic deployment on Git pushes is unverified. For redeployment use the project root, Vite and the included vercel.json. The build verifies the compressed model before packaging the API. Verify /api/health and /api/demo in preview before promoting. Local burst measurements below do not establish hosted capacity.

## Run locally

Run **python start.py** with Python 3.12 and open http://127.0.0.1:3000 after startup. The built React app is included. First startup downloads the Python packages. Live access is off by default locally.
The trained model is compressed in Git. Startup and Docker unpack and verify it automatically. Before standalone tests or study scripts run `python prepare_model.py` once. This preserves the original model and predictor checksums.


## Reviewer demo

1. Scan google.com and then amazon.in. Compare the original classifier output with the experimental screening score. The second report still requests review because its original score exceeds 75%.
2. Try Page scan → Saved HTML → Compare changes → Scan page. Switch between Page preview and HTML outline. Inspect the changed form destinations. The preview uses inert layout blocks. No scripts run.
3. Use Model Insights to compare the 2.2 experiment with the frozen model. The standalone offline review and historical reports cover the base release. Keep those results separate.
4. Use History only with non-sensitive inputs. Browser-local history is opt-in. Paths can still contain personal information. The server receives submitted data. No account login, central scan database or cross-device storage is included. Use this build on loopback.

## Evidence and limits

* The frozen model keeps 55 features, predictions, path contributions and its 50% threshold. The strongest positive contribution on Google and Amazon was the character pattern logit. It measures URL spelling, not ownership.
* Added an offline membership check against a hashed Tranco top 10,000 snapshot (ZIP entry dated 2026-12-30). Source https://tranco-list.eu/top-1m.csv.zip. Cite Le Pochat et al., Tranco, NDSS 2019. A rank cannot establish safety. Check source terms before redistributing. This later ranking can bias a retrospective test. A future prospective evaluation should freeze the rank file before collecting labels.
* Only a bare HTTPS homepage (including inferred HTTPS and optional www) with no checks, heuristic warning, explicit port, query, fragment, or brand conflict can qualify. A regularized log-odds adjustment fitted to 142 distinct matching calibration-bucket domains shifts the screening score. All 142 were benign. No qualifying phishing example exists in the 60 eligible test rows either. The result is experimental. A compromised popular homepage could be underestimated. A base score of 75% or above still requires at least review. Expected-domain, page and redirect warnings can raise the verdict. Never use this score to auto-approve a link.
* API fields probability and classification are frozen outputs. screeningScore and screeningLabel are the experiment. level and verdict include guidance. The 20,000 historical held-out rows gave TN/FP/FN/TP 8587/1413/2408/7592 originally and 8595/1405/2408/7592 after adjustment. The test set has previously been examined. This is a regression comparison, not an independent prospective result. Documentation URLs on Python and MDN still trigger false alarms. The historical study, evaluate_external.py baseline and public app should not be described as 2.2 measurements.
* studies/api-500.json contains hashed identifiers and results for a balanced subset of the same test set, 125 per source and class. 417 correct, 30 false alarms, 53 misses. All 55 values matched direct inference. No phishing page was contacted.
* studies/paired-22.json covers 50 controlled form changes across ten addresses, five sensitive field variants each. All 50 produced the expected receiver mismatch, change record and high warning. These are synthetic tests. No ownership, live phishing recall or zero-day detection claim follows.
* studies/snapshot-22.json covers ten benign retrieval attempts, eight saved pages inspected with previews and 32 matching XPath counts using the same parser family. Two skipped responses were 302 and 403. studies/live-22.json records the separate app live-fetch failures due to DNS in the test environment. Guardrails stayed in place.
* studies/load-22.json reports local URL and saved HTML bursts. The queue changed from 32 to 48 waiting with four workers. 40/40 small snapshots completed on rerun, up from 36. This is a single local run, not production capacity. See load-22-before.json for the earlier run.
* The UI integration test uses jsdom plus FastAPI. Dialog and download browser methods are simulated. No pixel, mobile device, actual download, Docker, Streamlit, GitHub Actions or hosted release verification is implied.

## Reproduce 2.2

Install requirements-test.txt and scikit-learn==1.8.0. Run python -m unittest -v and python paired_study.py. For UI tests use Node 24, npm ci and npm run build. Start python server.py and run npm run test:ui in another terminal. Keep the default loopback port and live scans disabled during local UI tests. Run python check_api.py after preparing data/3.json. For historical model replication see below. The 2.2 rank study requires the exact data/top.zip checked by rank_study.py, alongside the two original data archives. The daily URL rotates. To replay with the bundled membership table instead, run python rank_study.py --prepare --bundled. This regenerates local dataset files under ignored data/ and the rank artifacts. Never commit the source URL archives. check_snapshots.py separately requests only the fixed benign addresses, and check_pages.py requires PHISHLENS_LIVE=1 and working public DNS.

## Original project documentation

This package includes the website, Python API, trained model, source, tests and offline review. The scanner estimates risk. A low score cannot establish that a website is safe.

## Run the Docker version

1. Install and start Docker Desktop on Windows or macOS. On Linux use Docker Engine with Compose v2. On Windows use Linux containers.
2. Extract **PhishLens-2.2.zip**. Open PowerShell or Terminal inside the **PhishLens** folder containing `compose.yaml` and `Dockerfile`.
3. Run the following commands. The first build downloads the Python image and libraries. No Google account, training run or Node installation is needed.

```sh
docker compose up -d --build
docker compose ps
```

Open **http://127.0.0.1:3000/** once the container is healthy. Visit **http://127.0.0.1:3000/api/health** for the readiness check. If port 3000 is in use, create a file named `.env` beside `compose.yaml` with the line `PHISHLENS_PORT=3100`, rerun the start command and open port 3100 instead.

Try **Page scan → Saved HTML → Compare changes → Scan page**. You should see a sensitive field and an off-site form appear at an unchanged URL. Single URL, bulk predictions and saved HTML work without network access to the submitted sites. Browser history starts off. Do not enter private URLs, credentials or sensitive documents.

View logs with `docker compose logs --tail=60`. Stop the local service with `docker compose down`. To use plain Docker without Compose, use these commands instead.

```sh
docker build -t phishlens:local .
docker run --rm -p 127.0.0.1:3000:3000 phishlens:local
```

## Share a deployment

The local address works on the computer running Docker. To share the software directly, send the entire ZIP to your teammate. For an independent web deployment on your own managed container host, use this folder as the Docker build context, choose Dockerfile, expose the application on the provider's HTTP port, and set the health path to `/api/health`. The application honors the `PORT` environment variable and otherwise listens on port 3000. Enable HTTPS and request limits at the hosting edge. The container needs no database, permanent volume or API keys. Avoid logging request bodies. Verify the resulting HTTPS link in a signed-out browser before sharing it.

### Optional live inspection

The distributed Docker and Python versions default to **live fetching off**. Public classroom demos can use saved HTML. For an authenticated, rate-limited deployment with network controls that restrict outbound requests to public websites and block metadata, internal and reserved destinations, set `PHISHLENS_LIVE=1` and restart. For Compose, add that line to the local `.env` file and run `docker compose up -d`. Remove the setting and run the same command to turn it off again. Do not include your local `.env` file in a release.

The image runs as user 10001 with pinned Python packages in `runtime-lock.txt`. Compose mounts a read-only filesystem and drops Linux capabilities. The image contains the compiled UI from `dist/`. After editing UI source run `npm ci` and `npm run build` using Node 22.12+ or 24, then rebuild the container. To repeat the archived local speed experiment, run `python latency.py` on the host against a running instance on port 3000.

See **Study-guide.md** for the viva script, open-model comparison, reproduction commands and prospective study protocol. The most useful demo is **Page scan → Saved HTML → Compare changes → Scan page**. The optional expected domain is checked at label boundaries, including private suffixes, against the submitted host, any followed redirects and resolvable sensitive form targets. A match cannot lower risk. Snapshot comparisons use the same supplied source URL for both documents, do not authenticate the baseline, and compare selected counts plus sensitive destination hosts. They cannot detect every page or path change. API clients may pass an optional expected domain string in `expected` on either scan endpoint and optional earlier HTML in `baseline` with snapshot mode. The combined JSON request must fit within 1 MiB.

## Open the review without a server

Open dist/Review.html in any browser after unpacking. It includes the comparison, evidence, limitations and captured sample reports. It runs without sign-in or network access. These are snapshots from this release. Running new predictions requires the application below.

## Run without Docker

Use Python 3.12 in the extracted PhishLens directory. Run `python start.py` or `py -3.12 start.py` on Windows for automatic setup. During the first run the launcher creates an isolated environment and installs dependencies. To manage the environment manually use the following commands.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python server.py
```

On Windows PowerShell, replace the activation line with `.venv\Scripts\Activate.ps1`. Open http://localhost:3000 in a browser. The local launcher binds to loopback. For shared deployments review authentication, TLS, rate limits, request logging, data retention and dataset terms.

### Optional Streamlit interface

```sh
python -m pip install -r requirements-study.txt
python -m streamlit run streamlit_app.py
```

Both interfaces use the same model. The React and FastAPI website adds bulk analysis, local history, test cases, evaluation and review pages. The compact Streamlit interface supports URL-only, live page and pasted HTML inspection.

## Page scan

The optional Page scan tab adds static HTML inspection to the original URL estimate. The default Single URL and Bulk scan modes do not contact the submitted sites. To demonstrate the difference, select Page scan, choose Saved HTML and compare Simple page with Off-site form. The fixtures use the same URL. The second inert sample illustrates an off-site form target and contains a disabled field. No data is submitted.

- **Live website** requests a public HTTP or HTTPS document. A live request reveals the requested path and query to that site and can trigger tracking. Do not submit confidential, signed, password-reset or one-time links. No browser cookies, credentials or referrers are forwarded. Page scan never loads scripts, images or frames separately.
- **Saved HTML** accepts a pasted snapshot or a local HTML file in the React app. Supply the original address to resolve relative links. The server processes that text in memory without visiting the destination. Remove personal information and secrets first. The limit is 250,000 characters and the entire JSON request must fit within 1 MiB.
- **Reports** separate the original URL probability, HTML rules and overall verdict. A sensitive field in an off-site form, a sensitive HTTP page or an insecure sensitive form endpoint can raise the verdict to high risk. Other checks examine mismatched link labels, redirects across sites, hidden third-party frames, sensitive fields without forms and limited static content. External scripts or images alone are not evidence of phishing. The overall verdict uses the strongest warning, including the final URL on redirects. Failed page checks show as incomplete unless the original URL already warrants high risk. The server keeps a review flag on incomplete checks. Counts and findings are returned without the source markup or field values.
- **Limits** include content generated by JavaScript, personalized pages, consent or anti-bot screens, CSS and visual impersonation. A third-party sign-in provider may be legitimate. The URL-only performance figures do not measure these page rules. Evaluate them separately with labeled, timestamped HTML snapshots before deployment.

### Deployment and API

POST /api/page with JSON containing url and mode. Use mode "live" with no html field or "snapshot" with an html string. Only one page per request is supported. No bulk live retrieval is exposed.

The live downloader limits requests to public DNS names, public IPv4 addresses and standard ports, validates each redirect and rejects HTTPS downgrades. Direct connections pin a checked IP with hostname verification for TLS. Up to three HTTP redirects, 768 KiB of uncompressed HTML, 18,000 elements and a 16-second worker deadline are allowed. Non-HTML, compressed and oversized responses are rejected. The HTML parser runs in a separate process without executing page code. The live response contains a limited layout summary with selected heading text, placeholder blocks and destination categories. Static preview content is omitted from the browser history and download reports. It is not a screenshot or a full rendering. Four workers can run per server process.

Deploy behind authentication and rate limiting with outbound network controls that deny internal networks and metadata endpoints. The default downloader refuses an environment HTTP proxy unless the operator confirms that the proxy itself denies private and reserved destinations at connection time. Only for a trusted public-only proxy, set PHISHLENS_TRUST_PUBLIC_PROXY=1. A proxy resolves hosts separately and can see requests. The live website feature is intended for controlled classroom use.

## First review demonstration

1. Start with the low-risk example. Show the timestamp, normalized hostname, estimated score and the complete feature array. No connection is made to the entered domain.
2. Scan the high-risk example. Compare the host wording and the positive and negative contributions. The tree path deltas add to the initial log odds before applying the sigmoid. They explain this particular prediction. They do not show causality.
3. Select Bulk scan and load the 12 examples. Inspect the hidden destination, internationalized name and malformed hostname. Invalid input has no score. Open the familiar homepage example to show a possible false alarm.
4. Use Model Insights to switch between metrics and discuss the confidence intervals, confusion matrix and feature ablations. The website compares model predictions at 50%. Its three guidance bands and extra warnings have a different purpose and were not evaluated as a separate classifier.
5. Use Project Review for a printable explanation, existing work, sources, project contributions and limitations. Clear the browser history after a shared demo.

### Questions to expect

**What already exists?** Verified feeds such as PhishTank, deterministic rules, linear classifiers, and Hugging Face models including pirocheto's LinearSVM and URLBERT Tiny. URL-only machine learning already exists. These external systems have different coverage, costs and evaluation datasets.

**What did this project add?** A reproducible 55-input pipeline, a calibrated random forest, complete per-URL evidence, separate safety warnings, explicit validation failures and a comparison in which entire registrable domains are held out. This is a system and evaluation contribution. We cannot claim to have invented phishing classification.

**What improved?** On 20,000 test URLs, the random forest achieved 80.85% macro F1 and 89.28% ROC AUC. The original 30-feature gradient boosting design retrained on the new data achieved 72.58% macro F1. The paired gain was 8.26 percentage points (95% domain bootstrap interval 7.61–9.01). The previously reported 75.65% came from an earlier test split and is not the baseline in this comparison. Without the learned character feature, macro F1 was 74.53%. With only the first 30 inputs, the new forest scored 73.05%. Neither HTML checks nor live services are part of these metrics.

**What failed?** There were 1,413 false alarms and 2,408 missed phishing URLs. The blocklist used only training phishing URLs, so the disjoint test is a deliberately difficult cold-start scenario with zero possible matches. It cannot quantify a commercial feed’s protection. The dataset mix, especially differences in path lengths between sources, can introduce shortcuts. Class balance in a lab differs from deployment. Domain holdout alone cannot establish temporal zero-day detection. A stronger next experiment uses forward time splits, first-seen labels, time-matched threat feeds, and independent verification of later labels.

## Data and reproduction

Use the original archives in a fresh working copy. Training replaces the included model and evaluation. Treat URL strings as untrusted data and never visit them. Original records are not distributed with this release.

- [UCI PhiUSIIL Phishing URL Dataset](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset), Arvind Prasad and Shalini Chandra, [source paper](https://doi.org/10.1016/j.cose.2023.103545). Use the URL and label columns, with label 0 mapped to phishing. We derive our own features.
- [Kaggle Malicious URLs Dataset](https://www.kaggle.com/datasets/sid321axn/malicious-urls-dataset), sid321axn. Use only rows marked benign or phishing. Check the source terms for your use.

```sh
python -m pip install -r requirements-study.txt
mkdir data
curl -fL 'https://archive.ics.uci.edu/static/public/967/phiusiil+phishing+url+dataset.zip' -o data/uci.zip
curl -fL 'https://www.kaggle.com/api/v1/datasets/download/sid321axn/malicious-urls-dataset' -o data/kaggle.zip
python train.py data
python -m unittest -v
```

If Kaggle requests login, obtain the archive from its dataset page and keep the same file name. Compare SHA-256 values against artifacts/evaluation.json. The Python version, library versions, source ordering and public suffix snapshot all matter for exact reproduction. study-lock.txt records the clean environment used for verification.

- dataset.py checks 886,986 rows, excludes 128,977 unrelated labels, rejects 4,382 malformed entries, drops all 8,334 rows in 4,089 conflicting groups and collapses 6,442 unambiguous duplicates. Normalization uses IDNA, removes leading www. and ignores the scheme and root slash. Domain grouping uses the bundled suffix snapshot and a seeded hash. Sampled groups are asserted disjoint. The cap is 12 examples per domain per source and class, not across all classes or sources. The data were used in development, so this is not an external or temporal test.
- patterns.py learns a regularized logistic model from binary hashed 3–5 character sequences over up to 512 normalized characters. Four held-out domain folds generate training scores. A model fitted to all training domains scores the other three splits. Exported coefficients use no raw URLs. The 55th input is a logit, which can be negative. The 54 other features are generated in features.py. The brand flag uses a small hand-built list and can miss brands or flag legitimate addresses.
- train.py selects the highest uncalibrated validation macro F1 across logistic regression, two histogram boosting settings, random forest and Extra Trees. A separate sigmoid fit calibrates each candidate. The chosen random forest has 140 trees, maximum depth 19, minimum leaf size 4. Histogram boosting with 39 leaves scored 80.90% test F1 against 80.85% for the forest. The paired interval for the difference includes zero. Selection remains based on validation. The ablation script removes one feature group at a time while retaining the same configuration. The original boosting model is also refitted as a separate control.
- 72,000 training, 10,000 validation, 10,000 calibration, 20,000 test. A separate logistic fit on the raw tree scores calibrates probabilities. Logistic regression as a baseline uses standardized raw features. Fixed rules are defined by heuristic() in features.py.
- The script verifies the JSON export against the scikit-learn probabilities for every held-out URL. It computes 300 domain-cluster bootstrap replicates for 95% intervals. Macro precision, macro recall, macro F1, ROC AUC and the true negative, false positive, false negative, true positive counts are stored in that order. A class with undefined precision receives zero. Ablations retrain and recalibrate the same configuration.
- features.py validates syntax, applies IDNA, uses the offline suffix snapshot and removes the scheme, leading www. and a root slash from model inputs. The uncommon suffix flag compares the last label with a static common-suffix set. It is a coarse proxy and conveys no independent evidence of maliciousness.
- predictor.py reads only JSON, casts inputs to float32 for threshold comparisons and produces path contributions. The URL-only mode performs no page, DNS, WHOIS, reputation or redirect lookup. Extra warnings are kept separate from the predicted probability. Low risk is below 25% with no warning. High risk starts at 75%. Other valid inputs prompt review.

## Data handling

POST /api/scan accepts a JSON object with a urls array of 1–50 strings. The backend processes the strings in memory. Access logging is disabled when running server.py. With Save history switched on, the React app stores the most recent 100 reports in the current browser. History removes user information, queries and fragments from displayed addresses and hides malformed inputs. Paths and hosts can still contain sensitive data. Exports from a live report or batch can include the original input. Use example URLs or remove secrets first. The scanner cannot establish the safety of site content or detect defacement.

## References and credits

- [DynaPhish, USENIX Security 2023](https://www.usenix.org/conference/usenixsecurity23/presentation/liu-ruofan), [PhiUSIIL, Computers & Security 2024](https://doi.org/10.1016/j.cose.2023.103545), [Ji et al., USENIX Security 2025](https://www.usenix.org/conference/usenixsecurity25/presentation/ji). These are design references only. The team has no head-to-head comparison against earlier college submissions.

- [PhishTank](https://phishtank.org/), [LinearSVM model card](https://huggingface.co/pirocheto/phishing-url-detection), [URLBERT Tiny v4 model card](https://huggingface.co/CrabInHoney/urlbert-tiny-v4-phishing-classifier).
- Globe dots use public-domain [Natural Earth](https://www.naturalearthdata.com/) land geometry. Inter, React, React DOM, Scheduler and Lucide licenses are in licenses/. The Google mark identifies the sample domain only. No endorsement is implied.

## PhishLens 2.1 — rectification release

The application runtime/UI have been improved; the original trained classifier
and its experimental records remain frozen unless explicitly stated otherwise
in RELEASE-NOTES.md. The separately hosted original public site is not updated
by extracting or running this package.

The local page endpoint now uses four dedicated workers and a bounded waiting
queue of 48. A request may wait up to 10 seconds for admission, then the existing
16-second parsing/fetch deadline applies. The API returns a per-report
`verdict` of `Incomplete` for unavailable or partial inspection unless
high-risk evidence is present. On admission failure the existing URL model
result is preserved with `page.retryable`, `page.reasonCode` and
`page.retryAfterSeconds`. Treat HTTP 200 as successful report delivery, not
necessarily successful page inspection. `/api/health` reports aggregate queue
counters without raw URL or HTML data.

For regression checks, install the optional dependencies and run:

```bash
python -m pip install -r requirements-test.txt
python -m pip install -r requirements-study.txt
python -m unittest -v
```

For a local-only, controlled concurrent load test, launch the application and
run:

```bash
python studies/load_test_local.py --output local-load-results.json
```

See RELEASE-NOTES.md and Study-guide.md for verification details. The new model
experiments are separate from the released model; do not manually overwrite
artifacts/model.json with an experimental artifact or compare old metrics
against new weights.
