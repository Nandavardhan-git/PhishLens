"""Evaluate independently labeled URL strings and optional sanitized HTML snapshots.

CSV: url,label,source,html_file(optional),expected_domain(optional)
Use only independently labeled data not used for training or threshold selection.
Offline only; no destination or subresource is ever fetched.
Results contain URL hashes, not raw URLs, markup or credentials.
Run with the pinned study dependencies installed.
"""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss,
    confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score,
)
from predictor import ARTIFACTS
from rank_context import predict
from features import parse
from dataset import identity
from context_checks import expected_host, check_destination
from page_analysis import inspect_page


def digest(data):
    return hashlib.sha256(data).hexdigest()


def binary(y, pred):
    if not y:
        return {"n": 0}
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "n": len(y), "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "accuracy": float(accuracy_score(y, pred)),
        "phishingPrecision": float(precision_score(y, pred, zero_division=0)),
        "phishingRecall": float(recall_score(y, pred, zero_division=0)),
        "macroF1": float(f1_score(y, pred, average="macro", labels=[0, 1], zero_division=0)),
        "falsePositiveRate": float(fp/(fp+tn)) if fp+tn else None,
    }


def scores(y, probability):
    d = binary(y, [int(p >= .5) for p in probability])
    if not y:
        return d
    d["rocAuc"] = float(roc_auc_score(y, probability)) if len(set(y)) == 2 else None
    d["prAucAveragePrecision"] = float(average_precision_score(y, probability)) if len(set(y)) == 2 else None
    d["brier"] = float(brier_score_loss(y, probability))
    ece = 0.0
    for lo in range(10):
        ids = [i for i, p in enumerate(probability) if min(int(p*10), 9) == lo]
        if ids:
            ece += len(ids)/len(y) * abs(
                sum(probability[i] for i in ids)/len(ids) - sum(y[i] for i in ids)/len(ids)
            )
    d["ece10Bins"] = ece
    return d


def path_under(root, filename):
    path = (root / filename).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("HTML file unavailable inside designated snapshot directory.")
    if path.stat().st_size > 750000:
        raise ValueError("HTML file exceeds size limit.")
    markup = path.read_text(encoding="utf-8")
    if len(markup) > 250000:
        raise ValueError("HTML file exceeds character limit.")
    return markup


def study(csv_file, snapshots=None):
    entries = []
    seen = set()
    normalized_seen = set()
    domains = set()
    source_rows = defaultdict(list)
    unavailable = Counter()
    with csv_file.open(encoding="utf-8-sig", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f), 2):
            try:
                url = row["url"].strip()
                label = {"benign": 0, "phishing": 1}[row["label"].strip().lower()]
                source = row["source"].strip()
                if not source:
                    raise ValueError("Missing source.")
                key = digest(url.encode())
                parsed = parse(url)
                normalized = identity(parsed)
                if key in seen or normalized in normalized_seen:
                    raise ValueError("Duplicate URL, including normalized variants.")
                seen.add(key)
                normalized_seen.add(normalized)
                domains.add(parsed[2])
                expected = expected_host(row.get("expected_domain"))
                p = check_destination(predict(url), expected)
                record = {
                    "id": key, "source": source, "truth": label,
                    "baseScore": p["probability"], "urlScore": p["screeningScore"], "urlGuidance": p["level"],
                    "hasHTML": bool(row.get("html_file", "").strip()),
                }
                if record["hasHTML"]:
                    if snapshots is None:
                        raise ValueError("Supply --snapshots for HTML files.")
                    markup = path_under(snapshots, row["html_file"].strip())
                    h = inspect_page(url, markup, expected=expected)
                    record.update({
                        "htmlStatus": h["page"]["status"],
                        "pageVerdict": h["verdict"],
                    })
                    if h["page"]["status"] != "inspected":
                        unavailable[h["page"]["status"]] += 1
                entries.append(record)
                source_rows[source].append(record)
            except (ValueError, KeyError, OSError, UnicodeError, TypeError, AttributeError) as exc:
                # Fail audibly rather than silently treating invalid data as benign.
                raise ValueError(f"Invalid input at CSV row {idx}. Check labels, duplicate URLs, URLs and HTML paths.") from exc
    subset = [r for r in entries if r["hasHTML"]]
    coverage = [r for r in subset if r["htmlStatus"] == "inspected"]
    compare = {
        "nLabeledHTML": len(subset),
        "fullyInspected": len(coverage),
        "notFullyInspected": dict(unavailable),
        "allCasesGuidanceCounts": dict(Counter(r["pageVerdict"] for r in subset)),
        "warning": "The paired experiment below uses identical fully-inspected cases. Incomplete cases are not counted as successful inspections.",
    }
    if coverage:
        truth = [r["truth"] for r in coverage]
        compare["urlOnlyBinary"] = scores(truth, [r["urlScore"] for r in coverage])
        compare["urlOnlyHighRisk"] = binary(truth, [int(r["urlGuidance"]=="High risk") for r in coverage])
        compare["combinedHighRisk"] = binary(truth, [int(r["pageVerdict"]=="High risk") for r in coverage])
        compare["urlOnlyReviewOrHigh"] = binary(truth, [int(r["urlGuidance"] in ("Review","High risk")) for r in coverage])
        compare["combinedReviewOrHigh"] = binary(truth, [int(r["pageVerdict"] in ("Review","High risk")) for r in coverage])
    return {
        "modelSHA256": digest((ARTIFACTS/"model.json").read_bytes()),
        "labelsSHA256": digest(csv_file.read_bytes()),
        "uniqueDomains": len(domains),
        "baseUrlOnly": scores([r["truth"] for r in entries], [r["baseScore"] for r in entries]),
        "urlOnly": scores([r["truth"] for r in entries], [r["urlScore"] for r in entries]),
        "bySource": {name:scores([r["truth"] for r in rows],[r["urlScore"] for r in rows]) for name,rows in source_rows.items()},
        "htmlComparison": compare,
        "records": entries,
        "caveat": "Data source quality and actual temporal/train/test independence must be established by the experimenter. Results do not prove zero-day detection.",
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels", type=Path)
    ap.add_argument("--snapshots", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    args.output.write_text(json.dumps(study(args.labels, args.snapshots), indent=2), encoding="utf-8")
