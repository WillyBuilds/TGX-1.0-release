"""Check that Diabetes 130 files reach the cache only after validation."""

import hashlib
import io
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "datasets/diabetes130"))
import fetch  # noqa: E402


@pytest.mark.parametrize("valid", [False, True])
def test_fetch_checks_both_files_before_publishing(tmp_path, monkeypatch, valid):
    table = b"one,two\n1,2\n"
    mapping = b"one,label\n1,example\n"
    files = {"diabetic_data.csv": table, "IDS_mapping.csv": mapping}
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zip_file:
        zip_file.writestr("diabetic_data.csv", table)
        zip_file.writestr("IDS_mapping.csv", mapping if valid else b"different bytes")
    archive.seek(0)
    monkeypatch.setattr(fetch, "HERE", tmp_path)
    monkeypatch.setattr(fetch, "SHA256", {name: hashlib.sha256(data).hexdigest() for name, data in files.items()})
    monkeypatch.setattr(fetch, "ROWS", 1)
    monkeypatch.setattr(fetch, "COLS", 2)
    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda *args, **kwargs: archive)

    assert fetch.main() == (0 if valid else 1)
    if valid:
        for name, data in files.items():
            assert (tmp_path / name).read_bytes() == data
        assert "checked" in (tmp_path / "CHECKSUMS.txt").read_text()
    else:
        assert not list(tmp_path.iterdir())
