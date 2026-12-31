"""Dataset hygiene and domain-separated experimental design."""

import csv, io, zipfile, random, hashlib
from collections import Counter, defaultdict
from features import parse, extract

SEED = 2311


def sha(s):
    return hashlib.sha256(s).hexdigest()


def identity(parsed):
    # Match the lexical model's treatment of protocols, www. and root slashes.
    u, host, *_ = parsed
    return (
        host.removeprefix("www."),
        u.port,
        u.netloc.rsplit("@", 1)[0] if "@" in u.netloc else "",
        u.path if u.path != "/" else "",
        u.query,
        u.fragment,
    )


def prepare(folder):
    unique = {}
    audit = Counter()
    sources = {}
    for name in ["uci", "kaggle"]:
        file = folder / (name + ".zip")
        sources[name] = sha(file.read_bytes())
        with zipfile.ZipFile(file) as z, z.open(z.namelist()[0]) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                audit["raw"] += 1
                if name == "uci":
                    url, y = row["URL"], 1 - int(row["label"])
                else:
                    if row["type"] not in ("benign", "phishing"):
                        audit["excluded"] += 1
                        continue
                    url, y = row["url"], int(row["type"] == "phishing")
                url = url.strip()
                try:
                    parsed = parse(url)
                except ValueError:
                    audit["invalid"] += 1
                    continue
                key = identity(parsed)
                if key not in unique:
                    unique[key] = (url, parsed[2], y, name, 1)
                else:
                    first, g, prior, src, num = unique[key]
                    unique[key] = (
                        first,
                        g,
                        prior if prior == y else None,
                        src,
                        num + 1,
                    )
        print("Finished", name, dict(audit), flush=True)
    buckets = defaultdict(list)
    for url, group, y, name, num in unique.values():
        if y is None:
            audit["conflictingRows"] += num
            audit["conflictingGroups"] += 1
            continue
        audit["duplicates"] += num - 1
        audit["clean"] += 1
        n = int(sha((str(SEED) + ":" + group).encode()), 16) % 10
        k = 0 if n < 6 else 1 if n == 6 else 2 if n == 7 else 3
        buckets[(k, name, y)].append((url, group))
    del unique
    assert audit["raw"] == sum(
        audit[k]
        for k in ["excluded", "invalid", "conflictingRows", "duplicates", "clean"]
    )
    rng = random.Random(SEED)
    folds = [[], [], [], []]
    for k, quota in enumerate([18000, 2500, 2500, 5000]):
        for name in ("uci", "kaggle"):
            for y in (0, 1):
                pool = buckets[(k, name, y)]
                rng.shuffle(pool)
                counts = Counter()
                used = 0
                for url, g in pool:
                    if counts[g] >= 12:
                        continue
                    counts[g] += 1
                    folds[k].append(
                        (extract(parse(url)), y, g, sha(url.encode()), name, url)
                    )
                    used += 1
                    if used == quota:
                        break
                print(k, name, y, len(pool), used, flush=True)
                assert used == quota
    return folds, dict(audit), sources
