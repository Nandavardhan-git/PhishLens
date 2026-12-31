"""Offline repeat of the external URL comparison. No submitted addresses are visited."""

import json, time
from pathlib import Path
import numpy as np
from dataset import prepare, sha
from train import metrics, confusion_matrix
from predictor import predict, ARTIFACTS


SVM = "pirocheto/phishing-url-detection"
BERT = "CrabInHoney/urlbert-tiny-v4-phishing-classifier"
PINS = {
    SVM: "44f3b19f705b52532e0aadf3d0d15dd892b8a2fb",
    BERT: "fd962a5cd04e20ceed46aa8a6e31a2b40d4c8916",
}
FILES = {
    "svm.onnx": "7ff77a089b1af78dc1d4d8b9056fdbe9b4791a71f7e484e0317655d05f2d22b3",
    "bert/model.safetensors": "5f8465219ef5fe99edd89c576af0f2f72386c3550e111be7d609384e3df2b6c6",
    "bert/tokenizer.json": "89a6203b3def4d83019141cff251f761cb8c49970ee4c5421f906bce7fd33504",
    "bert/config.json": "e536384f8fcb3938f0846b89fe3b833038f158646b650c06f69e4dd0a1c4d88f",
    "bert/tokenizer_config.json": "471de82da432c045f814282bf80be87b476c77dd03e98a8ad1c6337fdd235cf0",
    "bert/special_tokens_map.json": "5d5b662e421ea9fac075174bb0688ee0d9431699900b90662acd44b2a350503a",
    "bert/vocab.txt": "81b9c5180dcc2b905ab0713e54074afab4f3901cf574366a24771257e6c59cd9",
}


def download(folder):
    """Download only the listed files from pinned commits and verify before use."""
    from urllib.request import urlopen

    for name, digest in FILES.items():
        out = folder / name
        if out.exists() and sha(out.read_bytes()) == digest:
            continue
        repo, file = (SVM, "model.onnx") if name == "svm.onnx" else (BERT, out.name)
        with urlopen(
            f"https://huggingface.co/{repo}/resolve/{PINS[repo]}/{file}", timeout=120
        ) as r:
            buf = r.read(104857600)
        if sha(buf) != digest:
            raise ValueError("Unexpected artifact " + name)
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_bytes(buf)


def load(folder):
    import torch, onnxruntime as ort
    from transformers import BertTokenizerFast, BertForSequenceClassification

    for name, digest in FILES.items():
        if sha((folder / name).read_bytes()) != digest:
            raise ValueError("Unexpected artifact " + name)
    torch.set_num_threads(2)
    ort.disable_telemetry_events()
    o = ort.SessionOptions()
    o.intra_op_num_threads = 2
    o.inter_op_num_threads = 1
    svm = ort.InferenceSession(
        str(folder / "svm.onnx"), sess_options=o, providers=["CPUExecutionProvider"]
    )
    bert = BertForSequenceClassification.from_pretrained(
        folder / "bert", local_files_only=True, use_safetensors=True
    ).eval()
    tok = BertTokenizerFast.from_pretrained(folder / "bert", local_files_only=True)

    @torch.inference_mode()
    def run_bert(batch):
        enc = tok(
            batch,
            padding=True,
            truncation=True,
            max_length=tok.model_max_length,
            return_tensors="pt",
        )
        return bert(**enc).logits.softmax(1)[:, 1].numpy()

    return {
        "PhishLens": lambda batch: [predict(u)["probability"] for u in batch],
        "LinearSVM": lambda batch: svm.run(
            None, {"inputs": np.asarray(batch, dtype=str)}
        )[1][:, 1],
        "URLBERT Tiny v4": run_bert,
    }, tok


def compare(rows, folder):
    evaluation = json.loads((ARTIFACTS / "evaluation.json").read_text())
    digest = sha("".join(r[3] for r in rows).encode())
    assert digest == evaluation["splitHashes"][-1]
    urls = [r[5] for r in rows]
    y = np.array([r[1] for r in rows])
    methods, tok = load(folder)
    import re

    scheme = np.array([bool(re.match(r"^https?://", u, re.I)) for u in urls])
    tok.backend_tokenizer.no_truncation()
    tok.backend_tokenizer.no_padding()
    lengths = np.array([len(t.ids) for t in tok.backend_tokenizer.encode_batch(urls)])
    masks = {
        "All URLs": np.ones(len(y), bool),
        "Explicit scheme": scheme,
        "Missing scheme": ~scheme,
        "UCI": np.array([r[4] == "uci" for r in rows]),
        "Kaggle": np.array([r[4] == "kaggle" for r in rows]),
        "Over 64 tokens": lengths > 64,
    }
    report = dict(testHash=digest, artifacts=PINS, rows=len(rows), models={})
    for name, f in methods.items():
        f(urls[:2])
        t = time.perf_counter()
        p = np.concatenate([f(urls[i : i + 64]) for i in range(0, len(urls), 64)])
        assert p.shape == y.shape and np.all(np.isfinite(p))
        result = {"seconds": time.perf_counter() - t, "slices": {}}
        for label, mask in masks.items():
            if not mask.any():
                continue
            a = y[mask]
            b = p[mask]
            result["slices"][label] = dict(
                n=int(mask.sum()),
                metrics=metrics(a, b) if len(set(a)) > 1 else None,
                matrix=confusion_matrix(a, b >= 0.5, labels=[0, 1]).ravel().tolist(),
            )
        if name == "PhishLens":
            assert (
                result["slices"]["All URLs"]["matrix"]
                == evaluation["models"][0]["matrix"]
            )
        # Preserve explicit protocols and compare missing-prefix cases in pairs.
        normalized = ["https://" + u for u, m in zip(urls, scheme) if not m]
        q = p.copy()
        q[~scheme] = np.concatenate(
            [f(normalized[i : i + 64]) for i in range(0, len(normalized), 64)]
        )
        result["flips"] = int(np.sum((p >= 0.5) != (q >= 0.5)))
        for label, mask in (
            ("HTTPS added where absent", masks["All URLs"]),
            ("Missing scheme + HTTPS", ~scheme),
        ):
            result["slices"][label] = dict(
                n=int(mask.sum()),
                metrics=metrics(y[mask], q[mask]),
                matrix=confusion_matrix(y[mask], q[mask] >= 0.5, labels=[0, 1])
                .ravel()
                .tolist(),
            )
        report["models"][name] = result
        print(name, result["slices"]["All URLs"], result["seconds"], flush=True)
    (ARTIFACTS / "comparison.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download(args.weights)
    compare(prepare(args.archives)[0][-1], args.weights)
