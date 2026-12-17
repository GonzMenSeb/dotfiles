import shutil
import tempfile
from functools import cache
from pathlib import Path

from generate import nvimsite
from tests.render import pinned


@cache
def built_site():
    root = pinned.ichor_cache() / "render-site"
    final = root / nvimsite.fingerprint()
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
