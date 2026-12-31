"""Local prospective URL-only study. Supply one sanitized address per line on stdin.
Never visits submitted links. Preserve a read-only, independently dated copy of each
prediction log before obtaining labels. Local clocks and files are not tamper-proof.
"""

import argparse, csv, hashlib, json, sys, statistics
from datetime import datetime, timezone
from pathlib import Path


def stamp(t):
    dt = datetime.fromisoformat(t)
    if dt.tzinfo is None:
        raise ValueError("Use timestamps with an explicit UTC offset.")
    return dt.astimezone(timezone.utc)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def record(filename, stream):
    from predictor import ARTIFACTS, predict

    release = digest((ARTIFACTS / "model.json").read_bytes())
    old = read_log(filename) if filename.exists() else {}
    if old and next(iter(old.values()))["model"] != release:
        raise ValueError("Use a separate study per model.")
    with filename.open("a", encoding="utf-8") as out:
        for i, raw in enumerate(stream, 1):
            url = raw.strip()
            if not url:
                continue
            key = digest(url.encode())
            if key in old:
                continue
            try:
                report = predict(url)
            except ValueError:
                print(f"Invalid entry on line {i}. Skipped.", file=sys.stderr)
                continue
            row = dict(
                id=key,
                scored_at=report["timestamp"],
                score=report["probability"],
                model=release,
            )
            out.write(json.dumps(row) + "\n")
            out.flush()
            old[key] = row
            print(key)


def read_log(filename):
    rows = {}
    for line in filename.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["id"] in rows:
            raise ValueError("Duplicate prediction ID.")
        stamp(r["scored_at"])
        if not 0 <= r["score"] <= 1:
            raise ValueError("Invalid prediction.")
        rows[r["id"]] = r
    if len({x["model"] for x in rows.values()}) > 1:
        raise ValueError("Use a separate study per model.")
    return rows


def evaluate(rows, labels):
    seen = set()
    matrix = [0, 0, 0, 0]
    lead = []
    eligible = already = unknown = 0
    for r in labels:
        key = r["id"]
        if key not in rows or key in seen:
            raise ValueError("Unknown or duplicate label ID.")
        seen.add(key)
        if r["label"] not in ("phishing", "benign"):
            raise ValueError("Use independently verified phishing or benign labels.")
        phishing = r["label"] == "phishing"
        scored = stamp(rows[key]["scored_at"])
        if stamp(r["verified_at"]) <= scored:
            raise ValueError("Use labels verified after prediction.")
        positive = rows[key]["score"] >= 0.5
        matrix[2 * int(phishing) + int(positive)] += 1
        if not phishing:
            continue
        if not r["first_listed_at"]:
            unknown += 1
            continue
        delta = (stamp(r["first_listed_at"]) - scored).total_seconds()
        if delta <= 0:
            already += 1
            continue
        eligible += 1
        if positive:
            lead.append(delta / 3600)
    return dict(
        total=len(rows),
        labeled=len(seen),
        pending=len(rows) - len(seen),
        correct_benign=matrix[0],
        false_alarms=matrix[1],
        missed_phishing=matrix[2],
        detected_phishing=matrix[3],
        phishing_without_feed_time=unknown,
        phishing_already_listed=already,
        phishing_scored_before_listing=eligible,
        flagged_before_listing=len(lead),
        prelisting_recall=len(lead) / eligible if eligible else None,
        median_lead_hours=statistics.median(lead) if lead else None,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["record", "evaluate"])
    parser.add_argument("log", type=Path)
    parser.add_argument("--labels", type=Path)
    args = parser.parse_args()
    if args.mode == "record":
        record(args.log, sys.stdin)
    else:
        if not args.labels:
            parser.error("Supply --labels with a CSV file.")
        with args.labels.open(encoding="utf-8-sig", newline="") as file:
            print(
                json.dumps(evaluate(read_log(args.log), csv.DictReader(file)), indent=2)
            )
