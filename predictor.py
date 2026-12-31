"""Evaluate the exported scikit-learn trees and their additive path contributions."""

import math, json
from array import array
from pathlib import Path
from datetime import datetime, timezone
from patterns import score, bins
from features import extract, parse, NAMES, heuristic

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
MODEL = json.loads((ARTIFACTS / "model.json").read_text())
assert MODEL["features"] == NAMES


def evaluate(x):
    # scikit-learn casts tree inputs to float32 before threshold comparisons.
    if MODEL["float32"]:
        x = array("f", x)
    deltas = [
        MODEL["scale"] * w * v for w, v in zip(MODEL.get("weights", [0.0] * len(x)), x)
    ]
    base = MODEL["offset"]
    scale = MODEL["scale"]
    for tree in MODEL["trees"]:
        node = tree[0]
        base += scale * node[4]
        while node[0] >= 0:
            f, t, l, r, value = node
            node = tree[l if x[f] <= t else r]
            deltas[f] += scale * (node[4] - value)
    p = 1 / (1 + math.exp(-base - sum(deltas)))
    return p, base, deltas


def predict(raw):
    parsed = parse(raw)
    u, host, domain, _, _, is_ip, explicit = parsed
    x = extract(parsed) + [score(bins(parsed), MODEL["pattern"])]
    p, base, deltas = evaluate(x)
    checks = []
    if "@" in u.netloc:
        checks.append(
            "This URL contains user information. The destination follows the @ sign."
        )
    if is_ip:
        checks.append(
            "The destination is an IP address. Check it against a trusted source."
        )
    if x[7]:
        checks.append(
            "This hostname uses international characters. Check the spelling of the domain."
        )
    if explicit and u.scheme == "http":
        checks.append("This is an unencrypted HTTP link.")
    if x[22]:
        checks.append(
            "The URL contains another address. Its final destination is unknown."
        )
    if x[24]:
        checks.append("The link specifies a nonstandard port.")
    if x[11]:
        checks.append("The hostname contains account, payment or security wording.")
    if x[3] >= 3:
        checks.append("Several subdomains precede the registered domain.")
    if domain in {
        "bit.ly",
        "t.co",
        "tinyurl.com",
        "is.gd",
        "goo.gl",
        "ow.ly",
        "buff.ly",
        "cutt.ly",
        "rb.gy",
    }:
        checks.append(
            "This short link hides its destination. The scanner does not follow redirects."
        )
    return dict(
        host=host,
        domain=domain,
        probability=p,
        classification="Phishing" if p >= 0.5 else "Benign",
        level="High risk"
        if p >= 0.75
        else "Review"
        if p >= 0.25 or checks
        else "Low risk",
        flags=checks,
        features=dict(zip(NAMES, x)),
        base=base,
        contributions=dict(zip(NAMES, deltas)),
        heuristic=bool(heuristic(x)),
        timestamp=datetime.now(timezone.utc).isoformat(),
        model="PhishLens 2.0",
    )
