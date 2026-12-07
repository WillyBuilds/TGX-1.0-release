"""Check the raw Danish benchmark table with the pinned R reader."""

import sys
from pathlib import Path

import pandas as pd
import rdata

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paper/clean_gonogo"))
import raw_sets  # noqa: E402


def test_read_danish_acute_raw_table(tmp_path, monkeypatch):
    folder = tmp_path / "danish_acute"
    folder.mkdir()
    measurements = ("respirationsfrekvens", "puls", "systoliskblodtryk", "gcs")
    frame = pd.DataFrame({column: pd.array([10, None], dtype="Int32") for column in measurements})
    frame["inddage"] = pd.array([1, 3], dtype="Int32")
    frame["mort30"] = pd.array([0, 1], dtype="Int32")
    rdata.write_rda(folder / "primary.rda", {"primary": frame})
    monkeypatch.setattr(raw_sets, "C", tmp_path)

    raw = raw_sets.raw("danish_acute")

    assert raw["dead_30d"].tolist() == [0, 1]
    assert "mort30" not in raw
    assert str(raw["inddage"].dtype) == "int32"
    for column in measurements:
        assert raw[column].dtype == object
        assert raw[column].iloc[0] == 10
        assert pd.isna(raw[column].iloc[1])
