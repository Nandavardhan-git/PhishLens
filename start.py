"""Run python start.py from an unpacked project. No global package changes."""

from pathlib import Path
import os, sys, subprocess, venv, hashlib

root = Path(__file__).resolve().parent
os.chdir(root)
from prepare_model import prepare
prepare()
env = root / ".venv"
exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if sys.version_info < (3, 12):
    raise SystemExit("Install Python 3.12 or newer first.")
if not exe.exists():
    venv.create(env, with_pip=True)
stamp = env / "phishlens-runtime"
version = hashlib.sha256(Path("requirements.txt").read_bytes()).hexdigest()
if not stamp.exists() or stamp.read_text() != version:
    subprocess.run(
        [str(exe), "-m", "pip", "install", "-r", "requirements.txt"], check=True
    )
    stamp.write_text(version)
port = int(os.getenv("PORT", "3000"))
print(
    f"Open http://127.0.0.1:{port} in your browser after startup. Press Ctrl+C to stop.",
    flush=True,
)
try:
    sys.exit(
        subprocess.call(
            [str(exe), "server.py"], env={**os.environ, "HOST": "127.0.0.1"}
        )
    )
except KeyboardInterrupt:
    pass
