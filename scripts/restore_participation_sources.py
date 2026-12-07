"""Restore missing official source workbooks and PDFs with the release checksums."""
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data/sources/20261207"


def restore(path, record):
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError(f"Local file differs from the reviewed source: {path.name}")
        return
    with urlopen(record["url"], timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"The publisher has revised {path.name}. Preserve the dated release.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        file.write(data)
    Path(file.name).replace(path)


def main():
    december = json.loads((SOURCES / "source_manifest.json").read_text())
    for name, record in december["sources"].items():
        restore(SOURCES / name, record)
    november = json.loads((ROOT / "data/processed/parish_participation_2026-11-03_revised.json").read_text())
    for kind in ("early_source", "post_election_source"):
        for record in november[kind]["workbooks"]:
            restore(ROOT / record["file"], record)


if __name__ == "__main__":
    main()
