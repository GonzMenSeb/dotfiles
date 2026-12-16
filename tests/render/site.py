import hashlib
import shutil
import tempfile
from functools import cache
from pathlib import Path

from generate import nvimsite
from tests.render import pinned

INPUTS = (
    nvimsite.TOKENS,
    nvimsite.CHART_DATA,
    nvimsite.ROOT / "generate" / "nvimsite.py",
    nvimsite.ROOT / "spec" / "surfaces" / "nv.json",
    nvimsite.ROOT / "spec" / "surfaces" / "nv-review.json",
)


def fingerprint():
    digest = hashlib.sha256()
    for file in sorted(nvimsite.SITE.rglob("*")):
        if file.is_file():
            digest.update(f"{file.relative_to(nvimsite.SITE)}\0".encode() + file.read_bytes())
    for file in INPUTS:
        digest.update(file.read_bytes())
    names = set(nvimsite.source_names())
    digest.update("".join(line for line in (nvimsite.ROOT / "lock" / "downloads.tsv").read_text().splitlines(True)
                          if line.split("\t")[0] in names).encode())
    return digest.hexdigest()[:16]


@cache
def built_site():
    root = pinned.ichor_cache() / "render-site"
    final = root / fingerprint()
    if not (final / "share" / "nvim" / "site").is_dir():
        sources = {name: pinned.fetch(name) for name in nvimsite.source_names()}
        root.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(dir=root))
        nvimsite.build(staging / "share" / "nvim" / "site", sources)
        try:
            staging.rename(final)
        except OSError:
            shutil.rmtree(staging)
            if not (final / "share" / "nvim" / "site").is_dir():
                raise
    return final / "share"
