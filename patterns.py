"""A compact character-pattern model. No URL strings stored in its weights."""

import math
from zlib import crc32

SIZE = 1 << 17


def bins(parsed):
    u, host, *_ = parsed
    text = (
        "^"
        + host.removeprefix("www.")
        + ("" if u.path == "/" else u.path.lower())
        + ("?" + u.query.lower() if u.query else "")
        + ("#" + u.fragment.lower() if u.fragment else "")
        + "$"
    )
    b = text[:512].encode()
    return sorted(
        {
            crc32(b[j : j + k]) & (SIZE - 1)
            for k in (3, 4, 5)
            for j in range(len(b) - k + 1)
        }
    )


def score(ids, params):
    return params["bias"] + sum(params["coef"][i] for i in ids) / math.sqrt(
        max(1, len(ids))
    )


def cross_fit(folds, labels, seed):
    from features import parse
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from scipy.sparse import csr_matrix

    inputs = [bins(parse(r[5])) for f in folds for r in f]
    ends = np.cumsum([0] + list(map(len, inputs)))
    indices = np.fromiter(
        (i for row in inputs for i in row), dtype=np.int32, count=int(ends[-1])
    )
    vals = np.repeat(1 / np.sqrt(np.maximum(1, np.diff(ends))), np.diff(ends))
    a = csr_matrix((vals, indices, ends), shape=(len(inputs), SIZE))
    n = len(labels)
    parts = np.array([crc32(row[2].encode()) % 4 for row in folds[0]])
    out = np.empty(len(inputs))

    def fit(mask):
        return LogisticRegression(
            solver="liblinear", C=6, max_iter=200, random_state=seed
        ).fit(a[:n][mask], labels[mask])

    for j in range(4):
        valid = parts == j
        model = fit(~valid)
        out[:n][valid] = model.decision_function(a[:n][valid])
    final = fit(np.ones(n, dtype=bool))
    params = dict(coef=final.coef_[0].tolist(), bias=float(final.intercept_[0]))
    out[n:] = final.decision_function(a[n:])
    runtime = np.array([score(t, params) for t in inputs[n:]])
    np.testing.assert_allclose(out[n:], runtime, atol=1e-9)
    out[n:] = runtime
    return params, np.split(out, np.cumsum(list(map(len, folds)))[:-1])
