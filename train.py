"""Run python train.py data in the project directory to reproduce the study."""

import datetime, json, sys
from pathlib import Path
import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.ensemble import (
    GradientBoostingClassifier as GB,
    HistGradientBoostingClassifier as Hist,
    RandomForestClassifier as Forest,
    ExtraTreesClassifier as Extra,
)
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score, confusion_matrix
from patterns import cross_fit
from dataset import prepare, sha, SEED
from features import heuristic, NAMES


def metrics(a, b):
    tn, fp, fn, tp = confusion_matrix(a, b >= 0.5, labels=[0, 1]).ravel()
    return [
        (tp / max(1, tp + fp) + tn / max(1, tn + fn)) / 2,
        (tp / (tp + fn) + tn / (tn + fp)) / 2,
        tp / (2 * tp + fp + fn) + tn / (2 * tn + fp + fn),
        float(roc_auc_score(a, b)),
    ]


def raw(model, x):
    return (
        model.decision_function(x)
        if hasattr(model, "decision_function")
        else model.predict_proba(x)[:, 1]
    ).reshape(-1, 1)


def export(model, cal):
    scale = float(cal.coef_[0, 0])
    data = dict(
        scale=scale,
        offset=float(cal.intercept_[0]),
        features=NAMES,
        trees=[],
        float32=False,
    )
    if isinstance(model, Hist):
        data["offset"] += scale * float(model._baseline_prediction[0, 0])
        for (p,) in model._predictors:
            nodes = p.nodes
            # Internal values in sklearn's hist trees are not prediction scores.
            # Use sample-weighted descendant leaf expectations for explanations.
            tree = [None] * len(nodes)
            for j in reversed(range(len(nodes))):
                n = nodes[j]
                l, r = int(n["left"]), int(n["right"])
                if n["is_leaf"]:
                    tree[j] = [-1, 0, 0, 0, float(n["value"])]
                else:
                    val = (
                        tree[l][4] * nodes[l]["count"] + tree[r][4] * nodes[r]["count"]
                    ) / n["count"]
                    tree[j] = [
                        int(n["feature_idx"]),
                        float(n["num_threshold"]),
                        l,
                        r,
                        float(val),
                    ]
            data["trees"].append(tree)
    elif isinstance(model, (Forest, Extra, GB)):
        data["float32"] = True
        estimators = (
            model.estimators_[:, 0] if isinstance(model, GB) else model.estimators_
        )
        for est in estimators:
            t = est.tree_
            values = (
                t.value[:, 0, 0] * model.learning_rate
                if isinstance(model, GB)
                else t.value[:, 0, 1] / len(estimators)
            )
            data["trees"].append(
                list(
                    zip(
                        t.feature.tolist(),
                        t.threshold.tolist(),
                        t.children_left.tolist(),
                        t.children_right.tolist(),
                        values.tolist(),
                    )
                )
            )
    else:
        standard, lr = model.steps[0][1], model.steps[1][1]
        weights = lr.coef_[0] / standard.scale_
        data["weights"] = weights.tolist()
        data["offset"] += float(scale * (lr.intercept_[0] - weights @ standard.mean_))
    return data


def study(folds, audit, sources):
    out = Path("artifacts")

    def arr(f):
        return np.asarray([r[0] for r in f]), np.asarray([r[1] for r in f])

    (X, y), (V, vy), (C, cy), (T, ty) = map(arr, folds)
    pattern, columns = cross_fit(folds, y, SEED)
    X, V, C, T = [np.column_stack([x, col]) for x, col in zip([X, V, C, T], columns)]
    print("Pattern model fit", flush=True)
    groups = [set(r[2] for r in f) for f in folds]
    assert not any(groups[i] & groups[j] for i in range(4) for j in range(i))
    assert len({r[3] for f in folds for r in f}) == sum(map(len, folds))
    report = dict(
        date=str(datetime.date.today()),
        seed=SEED,
        sklearn=sklearn.__version__,
        sources=sources,
        audit=audit,
        counts=list(map(len, folds)),
        domains=list(map(len, groups)),
        features=NAMES,
        overlap=0,
        splitHashes=[sha("".join(r[3] for r in f).encode()) for f in folds],
        featureHash=sha(Path("features.py").read_bytes()),
        codeHashes={
            p: sha(Path(p).read_bytes())
            for p in [
                "features.py",
                "dataset.py",
                "patterns.py",
                "train.py",
                "predictor.py",
            ]
        },
    )
    specs = dict(
        n_estimators=140, max_depth=19, min_samples_leaf=4, random_state=SEED, n_jobs=2
    )
    hist = dict(
        early_stopping=False,
        learning_rate=0.09,
        l2_regularization=2,
        min_samples_leaf=24,
        random_state=SEED,
    )
    candidates = {
        "Logistic regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=2000)
        ),
        "Hist boosting · 15 leaves": Hist(max_iter=160, max_leaf_nodes=15, **hist),
        "Hist boosting · 39 leaves": Hist(max_iter=250, max_leaf_nodes=39, **hist),
        "Random forest": Forest(**specs),
        "Extra trees": Extra(**specs),
    }
    scores = {}
    validation = {}
    for name, m in candidates.items():
        m.fit(X, y)
        validation[name] = metrics(vy, m.predict_proba(V)[:, 1])[2]
        print(name, validation[name], flush=True)
    winner = max(validation, key=validation.get)
    report.update(
        winner=winner,
        validation=validation,
        params={
            k: v
            for k, v in candidates[winner].get_params().items()
            if isinstance(v, (int, str, float))
        },
    )

    def calibrated(model, idx):
        cal = LogisticRegression().fit(raw(model, C[:, idx]), cy)
        return cal, cal.predict_proba(raw(model, T[:, idx]))[:, 1]

    for name, m in candidates.items():
        c, p = calibrated(m, slice(None))
        if name == winner:
            (out / "model.json").write_text(
                json.dumps({**export(m, c), "pattern": pattern}, separators=(",", ":"))
            )
            from predictor import evaluate

            served = [evaluate(row)[0] for row in T]
            np.testing.assert_allclose(served, p, rtol=1e-10, atol=1e-10)
            report["exportChecks"] = len(served)
            print("Serving parity", len(served), flush=True)
        scores[name] = p
    selected = candidates[winner]
    prob = scores.pop(winner)
    scores = {"PhishLens": prob, **scores}
    legacy = GB(
        max_depth=4,
        n_estimators=115,
        learning_rate=0.09,
        min_samples_leaf=30,
        random_state=SEED,
    ).fit(X[:, :30], y)
    scores["Original · refit"] = calibrated(legacy, slice(0, 30))[1]
    report["ablation"] = []
    for name, inds in [
        ("25 added features", list(range(30, len(NAMES)))),
        ("Character pattern model", [54]),
        (
            "Host structure",
            [1, 2, 3, 4, 5, 6, 7, 9, 10, 29, 34, 35, 36, 37, 38, 39, 40, 41],
        ),
        ("Character distribution", [8, 12, 13, 14, 15, 30, 31, 32, 33, 46, 50, 53]),
        ("Sensitive words", [11, 25, 49]),
        ("Path and query", [16, 17, 18, 19, 20, 22, 23, 28, *range(42, 54)]),
    ]:
        idx = [i for i in range(len(NAMES)) if i not in inds]
        m = clone(selected).fit(X[:, idx], y)
        _, b = calibrated(m, idx)
        if name == "25 added features":
            scores["30 features only"] = b
        report["ablation"].append([name, metrics(ty, b)[2], [NAMES[i] for i in inds]])
        print(name, report["ablation"][-1][1], flush=True)
    known = {r[3] for r in folds[0] if r[1]}
    scores["Fixed rules"] = np.array([heuristic(row) for row in T])
    scores["Exact blocklist"] = np.array([int(r[3] in known) for r in folds[3]])
    report["bySource"] = {}
    for name in ["uci", "kaggle"]:
        rows = np.array([r[4] == name for r in folds[3]])
        report["bySource"][name] = dict(
            n=int(rows.sum()),
            metrics=metrics(ty[rows], prob[rows]),
            matrix=confusion_matrix(ty[rows], prob[rows] >= 0.5).ravel().tolist(),
        )
    _, inv = np.unique([r[2] for r in folds[3]], return_inverse=True)
    order = inv.argsort()
    clusters = np.split(order, np.flatnonzero(np.diff(inv[order])) + 1)
    gen = np.random.default_rng(SEED)
    stats = {k: [] for k in scores}
    report["bootstrap"] = 300
    for _ in range(report["bootstrap"]):
        i = np.concatenate(
            [clusters[j] for j in gen.integers(len(clusters), size=len(clusters))]
        )
        for k, b in scores.items():
            stats[k].append(metrics(ty[i], b[i]))
    report["models"] = [
        dict(
            name=k,
            metrics=metrics(ty, p),
            ci=np.percentile(stats[k], [2.5, 97.5], axis=0).T.tolist(),
            deltaCI=np.percentile(
                np.asarray(stats["PhishLens"])[:, 2] - np.asarray(stats[k])[:, 2],
                [2.5, 97.5],
            ).tolist(),
            brier=float(np.mean((p - ty) ** 2)),
            matrix=confusion_matrix(ty, p >= 0.5).ravel().tolist(),
        )
        for k, p in scores.items()
    ]
    (out / "evaluation.json").write_text(json.dumps(report, indent=2))
    print([(v["name"], v["metrics"], v["matrix"]) for v in report["models"]])


if __name__ == "__main__":
    study(*prepare(Path(sys.argv[1] if len(sys.argv) > 1 else "data")))
