"""Verified fallback acquisition for the public development datasets."""

import hashlib
import io
import sys
from pathlib import Path
from urllib.error import URLError

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "datasets"))
import open_sets  # noqa: E402


@pytest.mark.parametrize("corrupt", [False, True])
def test_fetch_uses_mirror_and_checks_bytes_before_caching(tmp_path, monkeypatch, corrupt):
    primary, mirror = "https://source.example/data", "https://mirror.example/data"
    data = b"public dataset contents"
    sha = hashlib.sha256(data).hexdigest()
    downloads = []

    def fetch(request, timeout):
        downloads.append(request.full_url)
        if request.full_url == primary:
            raise URLError("source unavailable")
        return io.BytesIO(b"different data" if corrupt else data)

    monkeypatch.setattr(open_sets, "CACHE", tmp_path)
    monkeypatch.setitem(
        open_sets.SETS, "fixture", {"files": {"test.csv": (primary, sha)}, "mirrors": {"test.csv": (mirror,)}}
    )
    monkeypatch.setattr(open_sets.urllib.request, "urlopen", fetch)
    cached = tmp_path / "fixture" / "test.csv"
    if corrupt:
        with pytest.raises(SystemExit, match="sha256"):
            open_sets.fetch("fixture")
        assert not cached.exists()
    else:
        assert open_sets.fetch("fixture") == cached.parent
        assert cached.read_bytes() == data
        assert open_sets.fetch("fixture") == cached.parent
    assert downloads == [primary, mirror]
