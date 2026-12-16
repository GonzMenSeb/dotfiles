import hashlib
import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def ichor_cache():
    if os.environ.get("ICHOR_CACHE"):
        return Path(os.environ["ICHOR_CACHE"])
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "ichor"


def fetch(name):
    script = f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/download.sh"; fetch_pinned "$1"'
    done = subprocess.run(["bash", "-c", script, "bash", name], env={**os.environ, "ICHOR_REPO": str(REPO)},
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"fetch_pinned {name} failed: {done.stderr.strip()}")
    return Path(done.stdout.strip())


def host_nvim():
    archive = fetch("neovim-linux-test")
    target = ichor_cache() / "test-nvim" / hashlib.sha256(archive.read_bytes()).hexdigest()
    binary = target / "bin" / "nvim"
    if binary.exists():
        return binary
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=target.parent))
    try:
        with tarfile.open(archive) as tar:
            tar.extractall(work, filter="data")
        (top,) = work.iterdir()
        try:
            top.rename(target)
        except OSError:
            if not binary.exists():
                raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return binary
