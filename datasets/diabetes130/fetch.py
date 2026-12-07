"""Download Diabetes 130-US Hospitals (1999-2008) from the official UCI page and check it.

  python datasets/diabetes130/fetch.py

Source: https://archive.ics.uci.edu/dataset/296 (licence CC BY 4.0, checked 17 Nov 2026).
Writes diabetic_data.csv and IDS_mapping.csv next to this file, plus CHECKSUMS.txt.
Stops with an error, and writes nothing, if a file is not byte for byte the one checked on 17 Nov 2026
(SHA-256 below), or if the table does not have the expected 101,766 rows and 50 columns.
"""

from __future__ import annotations

import csv
import hashlib
import io
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip"
HERE = Path(__file__).resolve().parent
SHA256 = {  # of the two files as downloaded and checked on 17 Nov 2026 (the same values as in CHECKSUMS.txt)
    "diabetic_data.csv": "0689e7ec031237dc63031b938805c48377748761a3b26acab621567afa24df97",
    "IDS_mapping.csv": "f1bb82b471cb34649352597572c9b1fb00bd27f77b9f5a22a03dc3eb1039749e",
}
ROWS, COLS = 101_766, 50


def main() -> int:
    if not URL.startswith("https://"):
        raise SystemExit("the download address must be an https address")
    with urllib.request.urlopen(URL, timeout=120) as r:  # noqa: S310  (fixed https address, checked above)
        blob = r.read()
    lines = [f"source  {URL}", f"zip     sha256 {hashlib.sha256(blob).hexdigest()}"]
    checked: dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for info in z.infolist():
            name = Path(info.filename).name
            if name not in SHA256:
                continue
            if name in checked:
                print(f"duplicate file in zip: {name}", file=sys.stderr)
                return 1
            data = z.read(info)
            got = hashlib.sha256(data).hexdigest()
            if got != SHA256[name]:
                print(f"{name}: not the file checked on 17 Nov 2026 (sha256 {got})", file=sys.stderr)
                return 1
            checked[name] = data
            lines.append(f"{name:<18} sha256 {got}  bytes {len(data)}")
    missing = SHA256.keys() - checked.keys()
    if missing:
        print("missing from zip:", ", ".join(sorted(missing)), file=sys.stderr)
        return 1
    with io.TextIOWrapper(io.BytesIO(checked["diabetic_data.csv"]), encoding="utf-8", newline="") as raw:
        rows = csv.reader(raw)
        columns = len(next(rows, []))
        records = sum(1 for _ in rows)
    if records != ROWS or columns != COLS:
        print(f"unexpected shape {records} x {columns}, want {ROWS} x {COLS}", file=sys.stderr)
        return 1
    lines.append(f"shape   {records} rows x {columns} columns (checked)")
    with tempfile.TemporaryDirectory(dir=HERE) as directory:
        staged = Path(directory)
        for name, data in checked.items():
            (staged / name).write_bytes(data)
        (staged / "CHECKSUMS.txt").write_text("\n".join(lines) + "\n")
        # Prepare treats the raw table's presence as the signal that the download finished.
        for name in ("IDS_mapping.csv", "CHECKSUMS.txt", "diabetic_data.csv"):
            (staged / name).replace(HERE / name)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
