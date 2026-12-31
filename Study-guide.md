# First review • PhishLens

## A one-minute answer

“We use established classifiers. The work we can demonstrate is how we clean the data, test on new domains and handle evidence the address alone cannot contain. We retrained the original design under the new evaluation protocol. It scored 72.58% macro F1. Keeping just the original inputs and switching to the forest gave 73.05%. With the expanded inputs it reached 80.85%. We can also show the same address before and after a sensitive form appears. The URL estimate is unchanged. The report identifies the new field and a new destination, and raises the warning. We have measured the URL classifier separately from those page rules.”

## What a reviewer can reproduce

| Existing approach | Specific limitation or test | Our response | Remaining limitation |
| --- | --- | --- | --- |
| [PhishTank](https://phishtank.org/) and exact-match feeds | A new entry may await submission and verification. Our simulated training list cannot match a held-out domain. | Score from address text, even with no list match. | We have no live feed comparison. |
| [McAfee WebAdvisor](https://www.mcafee.com/en-us/safe-browser/mcafee-webadvisor.html) | Browser protection is documented. Its public description does not supply a reproducible training split and model. | Expose the measurements, decision path, downloadable evaluation and saved-page comparison for the examiner. | We cannot infer McAfee's internal features or claim we outperform it. |
| [LinearSVM](https://huggingface.co/pirocheto/phishing-url-detection) | Adding a missing HTTPS prefix changed 2,487 of 8,425 predictions. | Normalize the URL before prediction. No binary decisions changed in that test. | Stability does not establish correctness. HTTP still raises an independent warning. |
| [URLBERT Tiny v4](https://huggingface.co/CrabInHoney/urlbert-tiny-v4-phishing-classifier) | Its tokenizer uses a 64-token window. Neither URL classifier sees a page change at a fixed address. | Combine URL features with a separate static inspection and compare earlier and current snapshots. | The learned pattern input uses a 512-character prefix. Scripts, styling and full visual identity are outside the checks. |
| Our earlier model | Retrained on the same split, it missed 3,338 phishing URLs and raised 2,125 false alarms. | The selected forest missed 2,408 and raised 1,413 false alarms. | HTML rules have no independent field estimate yet. |

Select **Project Review** to see the 2023–2025 publications and test results. Earlier college submissions were unavailable. Never imply the project invented HTML inspection or has zero errors.

## Demo in under two minutes

1. In **Model Insights** select **Model selection**. Show that the winning algorithm came from validation. Switching algorithms alone accounts for little of the observed difference. Show the feature ablation and the false alarms.
2. In **Project Review** expand **What if a user leaves out https://?**. Switch the comparison group between the original records and the HTTPS variant.
3. Choose **Page scan → Saved HTML → Compare changes**. Use **Check expected domain** and enter example.org. Turn off **Save history**. Click **Scan page**.
4. The entered host matches. The sensitive form host differs. The change report shows one additional sensitive field. Inspect the page preview and HTML outline. This is a controlled inert example using reserved domains.
5. Replace the current HTML with the earlier HTML and scan again. The counts now agree. No earlier markup is retained in history. A legitimate identity provider may still cause an off-site warning.
6. For the limitations question, explain that an unknown domain is different from a verified pre-listing detection. The study below is how we would test the latter.

## Repeat the open-model comparison

The two model repositories, pinned revisions, file hashes, CPU inference and metric code are in benchmark.py. The ZIP includes aggregate results and excludes third-party weights and labeled URLs. Use the two original archives described in README.md. Put the weights and datasets outside the web root. Use Python 3.12 with a separate study environment. On Linux this CPU example avoids CUDA dependencies.

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0+cpu
python -m pip install -r requirements-benchmark.txt
python benchmark.py data ../weights --download
```

Omit --download to reuse a verified local copy. The command replaces artifacts/comparison.json. Reload the site to see it. The test hash must match artifacts/evaluation.json. No URL in the test file is opened. The comparison uses ONNX probability column 1 and BERT softmax label 1, padded batches of 64 and truncation at the tokenizer limit. Positive means at least 0.5. The metrics array holds macro precision, macro recall, macro F1 and ROC AUC. Matrix order is true negative, false positive, false negative, true positive. The zero-change experiment adds HTTPS only to protocol-free records and holds the dataset labels fixed. It tests sensitivity to text formatting. It cannot show that a destination serves identical content over both protocols.

The two external models were used as released. Their original training distributions, tuning budgets and overlap with the test are unknown. PhishLens was fitted to other domains from the same two archives, which can favor it. Model card results on other datasets are not directly comparable. Filtered groups overlap. On the 1,600 examples longer than 64 tokens, URLBERT missed 49 phishing links and PhishLens missed 75. PhishLens produced 81 false alarms and URLBERT produced 272. State this trade-off if asked whether PhishLens always wins.

## Prospective test for earlier warnings

The supplied study tool is ready for new observations. No prospective results are claimed. Use lawful, consented sources of sanitized link text, including benign examples. Freeze the model and code, declare a collection period, choose one external feed, keep independent timestamped feed records, and sample without knowing outcomes. In a private directory outside the website run the following with the Python environment used for the project.

```sh
python prospective.py record ../predictions.jsonl < ../new-addresses.txt
python prospective.py evaluate ../predictions.jsonl --labels ../verified.csv
```

Use one URL per line. The tool prints an ID, the SHA-256 of the exact trimmed URL, and stores the first score, model digest and UTC time per ID. IDs are pseudonymous and can be guessed. Keep them and the input confidential. Obtain an independently dated, immutable copy of each prediction log before labeling. Local clocks and files alone are insufficient evidence.

After independent review supply CSV columns id,label,verified_at,first_listed_at. Label must be phishing or benign. Use UTC timestamps such as 2027-01-01T16:05:00Z with verification after prediction. Leave unknown first listings empty. Unverified records stay pending. The tool counts pending cases, unknown feed times and already listed links separately. Pre-listing recall uses confirmed phishing links scored strictly before their known first listing. Median lead time covers only those correctly flagged before listing. Report coverage, misses, false alarms and sampling bias alongside that time. A single feed cannot establish global first discovery. This protocol evaluates URL scores only.

## Independent evaluation workflow (2.1)

### 1. Fresh URL/HTML test cohort

Use independent labels from your chosen verified sources, preserve collection
dates and label provenance. Exclude training and calibration domains or
campaigns where possible. Do not choose samples based on model output.
Prepare a private CSV in the following format:

```csv
url,label,source,html_file,expected_domain
https://example.org/library,benign,controlled-example,library.html,example.org
```

This line is a format example, not real-world evaluation evidence. Labels must
be either benign or phishing. Optional HTML files must be sanitized snapshots
stored beneath your supplied snapshot folder. Do not browse active phishing
sites to collect them. Use an authorized institutional dataset or capture
environment managed by a security professional.

```bash
python evaluate_external.py labels.csv --snapshots snapshots --output evaluation-fresh.json
```

Without HTML omit the html_file column and --snapshots. Output stores URL
hashes, not raw URL strings or document content. It records confusion counts,
accuracy, class-specific metrics, macro F1, ROC AUC, PR-AUC (average precision),
Brier score and a 10-bin calibration error, with results by source. For HTML it
compares URL-only and combined guidance on exactly the same fully inspected
cases and separately reports incomplete/partial coverage. Report the total
attempted count and partial coverage, not only successful page inspections.
Do not describe controlled synthetic HTML fixtures as a real phishing dataset.

### 2. Reproduce the original split and candidate research

The two model studies under studies/ are isolated (run from the project root).
They never modify the released artifacts.

```bash
python studies/hard_benign_weighting.py data study-output/weighting
python studies/publisher_augmentation.py data studies/publisher-sitemap-sample.json study-output/publisher
```

Both require the original UCI and Kaggle zip archives matching the documented
SHA-256 hashes. The publisher experiment uses a frozen sample of URLs listed in
official sites' sitemaps; membership is an approximate benign label, not proof
of safety. Select it only from training bucket domains and validate on different
domain groups. The supplementary manifest contains no phishing destinations.
Use candidate results as research evidence, not as a guarantee that official
websites will always be classified correctly.

### 3. Genuine pre-listing study

Continue to use prospective.py. Before running a study, pre-register a named
feed, time window, source of candidate URLs and fixed threshold, then preserve a
dated, independently timestamped read-only copy of the prediction log. Record
verified label and first listing time later. Report the fraction of confirmed
phishing URLs that were flagged before listing **and** all missing feed
timestamps. A retrospective evaluation using URLs already present in a feed
does not establish pre-listing detection. A log alone is not trusted time
evidence.
