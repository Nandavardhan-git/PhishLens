# PhishLens | Evaluation report
31 December 2026 · [Scanner](https://phishlens-scan.vercel.app/#scan) · [Model insights](https://phishlens-scan.vercel.app/#model)

## Decision

Use PhishLens for triage. At the 0.50 screening threshold, 7,592 of 10,000 phishing addresses were detected and 1,405 of 10,000 benign addresses were flagged. The homepage adjustment removed eight false alarms with unchanged recall. Only 60 test addresses qualified, all benign. The ranking was collected later. There is no evidence here about phishing on qualifying homepages. ECE rose slightly. Treat scores as estimates, never a guarantee.

## Study design

The study used cached UCI and Kaggle folds separated by domain. Training used 72,000 addresses, validation 10,000, calibration 10,000 and testing 20,000 across 15,455 test domains. Each source contributed 5,000 benign and 5,000 phishing test strings. The ordered test URL hash matched the recorded split. No labeled destination needed to be opened. These are reused historical data. Precision will change with prevalence. At a hypothetical 1% phishing prevalence, keeping these rates fixed would yield roughly 5.2% precision.

## Twenty measures

Phishing is positive. All values are decimals. The first two columns cover all cases. Source columns use screening. Lower values are preferable for FPR, FNR, FDR, FOR, Brier, log loss and ECE.

|Measure|Original|Screening|UCI|Kaggle|Interpretation|
|---|---:|---:|---:|---:|---|
|Accuracy|0.808950|0.809350|0.815100|0.803600|Correct decisions|
|Precision|0.843087|0.843837|0.875387|0.816250|Phishing among alerts|
|Recall|0.759200|0.759200|0.734800|0.783600|Phishing caught|
|Specificity|0.858700|0.859500|0.895400|0.823600|Benign correctly cleared|
|F1|0.798948|0.799284|0.798956|0.799592|Harmonic mean of precision and recall|
|NPV|0.780991|0.781151|0.771498|0.791923|Benign among negatives|
|FPR|0.141300|0.140500|0.104600|0.176400|Benign flagged|
|FNR|0.240800|0.240800|0.265200|0.216400|Phishing missed|
|FDR|0.156913|0.156163|0.124613|0.183750|False alerts among alerts|
|FOR|0.219009|0.218849|0.228502|0.208077|Misses among negatives|
|Balanced accuracy|0.808950|0.809350|0.815100|0.803600|Mean sensitivity and specificity|
|Macro precision|0.812039|0.812494|0.823442|0.804087|Mean precision across classes|
|Macro recall|0.808950|0.809350|0.815100|0.803600|Mean recall across classes|
|Macro F1|0.808476|0.808869|0.813900|0.803521|Mean class F1|
|MCC|0.620982|0.621836|0.638488|0.607686|Matthews correlation from −1 to 1|
|ROC AUC|0.892773|0.893469|0.891926|0.892652|Ranking across thresholds|
|Average precision|0.900114|0.900522|0.910609|0.884999|Precision weighted by recall gains|
|Brier score|0.133122|0.132791|0.129086|0.136496|Mean squared score error|
|Log loss|0.415230|0.414189|0.404231|0.424147|Penalty for confident errors|
|ECE (10 bins)|0.033775|0.034029|0.024981|0.049704|Weighted absolute calibration gap in 10 equal-width bins|

Balanced accuracy equals macro recall by definition. Accuracy also matches them here because the classes are balanced.

|Cohort|True negatives|False positives|False negatives|True positives|
|---|---:|---:|---:|---:|
|Original|8587|1413|2408|7592|
|Screening|8595|1405|2408|7592|
|UCI screening|4477|523|1326|3674|
|Kaggle screening|4118|882|1082|3918|

Kaggle generated more false alarms and UCI generated more misses. Review these cohorts separately before choosing a new threshold on validation data.

### What the user sees

Guidance combines thresholds and warnings. Of 10,000 phishing cases, 6,520 showed High risk, 2,985 Review and **495 Low risk**. Among benign cases the counts were 674, 3,132 and 6,194. Treating Review as a warning catches 95.05% of phishing while warning on 38.06% of benign cases. This tradeoff differs from the binary evaluation.

## Reproduced comparisons

The refit reproduced the serving model byte for byte, including 20,000 export checks. All nine confusion matrices matched. The only numeric drift was below 3 × 10⁻¹⁷ in Extra Trees Brier score. The base forest macro F1 interval was 0.8022–0.8140 from 300 domain bootstrap samples.

|Method|Macro precision|Macro recall|Macro F1|ROC AUC|Brier|
|---|---:|---:|---:|---:|---:|
|PhishLens|0.81204|0.80895|0.80848|0.89277|0.13312|
|Logistic regression|0.79927|0.79810|0.79790|0.88151|0.13987|
|Hist boosting · 15 leaves|0.81302|0.80815|0.80740|0.89336|0.13198|
|Hist boosting · 39 leaves|0.81542|0.80985|0.80901|0.89528|0.13070|
|Extra trees|0.80562|0.80120|0.80048|0.88480|0.13721|
|Original · refit|0.73024|0.72685|0.72584|0.79626|0.18218|
|30 features only|0.73600|0.73170|0.73047|0.80434|0.17842|
|Fixed rules|0.65052|0.54575|0.45005|0.54575|0.45425|
|Exact blocklist|0.25000|0.50000|0.33333|0.50000|0.50000|

The 39-leaf boosting model had slightly higher test macro F1. The forest won on validation. Switching based on this test would bias future comparisons. The exact blocklist only knows training URLs, so a domain-separated test strongly limits its coverage.

|Removed group|Refit macro F1|Drop from full forest|
|---|---:|---:|
|25 added features|0.730472|0.078004|
|Character pattern model|0.745343|0.063133|
|Host structure|0.806188|0.002288|
|Character distribution|0.805891|0.002585|
|Sensitive words|0.807475|0.001001|
|Path and query|0.806588|0.001888|

The character-pattern input made the largest individual contribution in these removal tests. Groups overlap, so drops cannot be added.

## Feature audit

All 1,100,000 values were finite and matched a second calculation within 10⁻⁹. Both calculations share URL parsing, dictionaries and pattern weights. This checks extraction consistency and feature order. Shared parsing errors remain possible. The audit also reconstructed the original score from contributions on every row. Splits count forest nodes, which do not measure causal importance.

|No.|Input|Nonzero rows|Distinct values|Forest splits|Mismatches|
|---:|---|---:|---:|---:|---:|
|1|URL length|20000|325|18963|0|
|2|Host length|20000|112|16623|0|
|3|Domain label length|20000|43|15730|0|
|4|Subdomain depth|3583|18|2988|0|
|5|Host hyphens|2480|13|2590|0|
|6|Host digits|1951|44|2014|0|
|7|IP address|97|2|30|0|
|8|Internationalized host|21|2|11|0|
|9|Host entropy|20000|1686|22926|0|
|10|Digit fraction in host|1951|286|3104|0|
|11|Longest host label|20000|57|15672|0|
|12|Host keywords|443|7|608|0|
|13|URL entropy|20000|6991|24529|0|
|14|Digit fraction|5671|1382|9115|0|
|15|Symbol fraction|20000|999|20337|0|
|16|Longest digit run|5671|32|6245|0|
|17|Path length|9054|182|10282|0|
|18|Path segments|9053|18|5240|0|
|19|Query length|1586|225|2330|0|
|20|Query fields|1586|14|1271|0|
|21|Encoded bytes|264|43|390|0|
|22|At signs|137|3|150|0|
|23|Extra URL schemes|128|6|166|0|
|24|Repeated slashes|26|2|57|0|
|25|Nonstandard port|14|2|1|0|
|26|Sensitive words|1262|9|1479|0|
|27|Hyphens|5134|29|5018|0|
|28|Periods|20000|23|5890|0|
|29|Equals signs|1517|17|1333|0|
|30|Uncommon suffix|3029|2|2361|0|
|31|Label entropy|19983|778|22053|0|
|32|Label vowel fraction|18943|159|20676|0|
|33|Longest consonant run|19779|12|12279|0|
|34|Label digit transitions|1226|19|1286|0|
|35|Longest repeated run|20000|7|5715|0|
|36|Distinct host characters|20000|34|13822|0|
|37|Suffix length|20000|12|4219|0|
|38|Organization suffix|1462|2|1994|0|
|39|Education or government suffix|693|2|1459|0|
|40|Country suffix|4974|2|3471|0|
|41|Brand outside its domain|271|2|428|0|
|42|Short link service|0|1|48|0|
|43|File extension length|4368|15|4042|0|
|44|Server-side file|1357|2|1396|0|
|45|Executable or archive suffix|0|1|0|0|
|46|Path uppercase fraction|1869|457|4280|0|
|47|Path entropy|9053|3555|12084|0|
|48|Longest path segment|9053|151|9885|0|
|49|Fragment length|42|24|20|0|
|50|Decoded sensitive terms in path|699|7|815|0|
|51|Query entropy|1581|1029|2472|0|
|52|Long encoded token|1545|2|688|0|
|53|Extra domain in path|141|2|110|0|
|54|Character repetition in path|8648|868|10978|0|
|55|Character pattern logit|20000|19996|36381|0|

## Corrections and checks

- Features 42 and 45 were always zero on the holdout. Six controlled URLs tested short links, mixed-case ZIP and EXE suffixes, PHP with and without a dot and a double extension. All passed. The forest uses 54 inputs. Feature 45 now triggers a separate publisher warning and at least Review for listed literal suffixes. The score stays unchanged. Encoded filenames and file contents require separate checks.
- The external CSV evaluator now uses screening scores and applies the expected domain to both guidance paths. It preserves original scores for comparisons. No new independent labeled HTML corpus was available.
- The dashboard exposes both score columns and all feature rows while preserving dataset audit fields. The build, 46 Python tests and one React integration flow passed locally.
- A 500-address balanced subset replayed over the local API matched direct predictions and feature maps. It produced 220 true negatives, 30 false positives, 53 false negatives and 197 true positives. These cases overlap the holdout.
- All 50 synthetic HTML comparisons detected changed sensitive form destinations, raised High risk and preserved the URL score. These fixtures cover ten hosts and five field variants. They measure rule behavior only. Live HTML accuracy, current external competitor models, authentication, database persistence and production concurrency were outside this rerun.

## Reproduction

Use the repository README to install study and test dependencies and restore the two verified archives and model. Run the following from the project root with Python assertions enabled.

```sh
python rank_study.py --prepare --bundled
python audit_run.py
python -m unittest
python paired_study.py
npm ci
npm run build
```

With python server.py running locally, run python check_api.py and npm run test:ui in another terminal. For the full model refit use the training procedure in the README in a separate working copy. See artifacts/audit.json and artifacts/evaluation.json for unrounded values.

## Next validation

Freeze the threshold before collecting a fresh time-separated sample. Include legitimate sign-in and checkout pages, compromised popular domains, short links and downloads. Report HTML coverage and paired error differences on independently labeled snapshots. Keep incomplete scans visible.
