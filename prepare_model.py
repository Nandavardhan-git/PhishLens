"""Unpack the exact study model for local inference, tests and Docker."""
import gzip
import hashlib
from pathlib import Path
import tempfile

DIGEST = "8c766fff8170237fdaa79133699e0ffe562422f828ceb5fd6f12163622f45bfe"


def prepare():
    target = Path(__file__).resolve().parent / "artifacts" / "model.json"
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest() != DIGEST:
            raise RuntimeError("Different model.json found. Back it up and move it before restoring the release.")
        return
    with gzip.open(target.with_suffix(".json.gz"), "rb") as source:
        data = source.read(32760503)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise RuntimeError("Release model checksum mismatch")
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as output:
        output.write(data)
    tmp = Path(output.name)
    try:
        tmp.chmod(0o644)
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    prepare()
