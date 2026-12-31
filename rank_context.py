"""Optional offline evidence for exact, bare HTTPS homepages."""
import hashlib, json, math
from predictor import ARTIFACTS, predict as frozen
from features import parse

def fingerprint(domain):
    return hashlib.sha256(domain.encode()).hexdigest()[:32]

def eligible(raw, row, ranked):
    u, host, domain, *_ = parse(raw)
    return (host in (domain, "www."+domain) and u.scheme == "https"
            and u.path in ("", "/") and not u.query and not u.fragment
            and not u.port and not row["flags"] and u.netloc.lower() == host
            and not row["heuristic"] and not row["features"]["Brand outside its domain"]
            and fingerprint(domain) in ranked)

def adjust(p, offset):
    return p / (p + (1-p)*math.exp(-offset))

from functools import lru_cache
@lru_cache(maxsize=1)
def read_rank():
    data=json.loads((ARTIFACTS/"rank.json").read_text())
    return frozenset(data["domains"]),data["offset"]

def predict(raw):
    row=frozen(raw)
    ranked,offset=read_rank()
    applied=eligible(raw,row,ranked)
    p=row['probability']
    score=adjust(p,offset) if applied else p
    row.update(screeningScore=score,screeningLabel="Phishing" if score>=.5 else "Benign",
               homepageContext=applied,screeningVersion="2.2",baseLevel=row['level'])
    if applied:
        row['level']="High risk" if score>=.75 else "Review" if score>=.25 or p>=.75 else "Low risk"
        if p>=.75:
            row["flags"].append("The URL model gave a high score. Verify the address independently even though this homepage is widely used.")
    if row["features"]["Executable or archive suffix"]:
        row["flags"].append("This address names an executable or archive. Verify the publisher before downloading.")
        if row["level"] == "Low risk":
            row["level"] = "Review"
    return row
