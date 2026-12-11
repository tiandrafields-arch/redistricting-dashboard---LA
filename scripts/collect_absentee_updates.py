"""Collect newer statewide absentee reports without changing the archived map."""
import hashlib
import json
from datetime import datetime, date
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zoneinfo import ZoneInfo
import build_december_early_voting as build

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/processed/early_voting_2026-12-12.json"
OUT = ROOT / "data/processed/absentee_updates_20261212.json"
MANIFEST = ROOT / "data/sources/20261207/source_manifest.json"

def main():
    baseline = json.loads(BASE.read_text())
    manifest = json.loads(MANIFEST.read_text())
    now = datetime.now(ZoneInfo("America/Chicago"))
    if not date(2026, 12, 7) <= now.date() <= date(2027, 1, 8):
        return
    previous = json.loads(OUT.read_text()) if OUT.exists() else {"snapshots": []}
    with TemporaryDirectory() as tmp:
        build.SOURCES = Path(tmp)
        hashes = {}
        for name in ("statewide.xlsx", "parish.xlsx"):
            with urlopen(manifest["sources"][name]["url"], timeout=45) as response:
                raw = response.read(20_000_001)
            if len(raw) > 20_000_000:
                raise ValueError("Workbook exceeds size limit")
            (build.SOURCES / name).write_bytes(raw)
            hashes[name] = hashlib.sha256(raw).hexdigest()
        rows, _ = build.only(build.workbook_sheets(build.SOURCES / "statewide.xlsx"), "statewide worksheet")
        import re
        header = build.only((r["A"] for r in rows if "Election Date" in str(r.get("A"))), "report scope")
        cutoff = datetime.strptime(re.search(r"End Date (\d+/\d+/\d+)", header)[1], "%m/%d/%Y").date()
        if not date(2026, 12, 6) <= cutoff <= min(now.date(), date(2026, 12, 12)):
            raise ValueError("Unexpected reporting date")
        manifest["reporting_period_end"] = cutoff.isoformat()
        state, parishes, printed = build.statewide_sheet(manifest)
        districts, _, _, detail_printed = build.reconcile_detail(manifest, state, parishes)
        if set(parishes) != {r["parish_code"] for r in baseline["parishes"]}:
            raise ValueError("Parish scope changed")
        if datetime.fromisoformat(printed) <= datetime.fromisoformat(baseline["report_printed_at"]):
            return
        snapshots = previous["snapshots"]
        if snapshots and datetime.fromisoformat(printed) <= datetime.fromisoformat(snapshots[-1]["report_printed_at"]):
            return
        snapshot = {"reporting_period_end": cutoff.isoformat(), "report_printed_at": printed,
                    "detail_report_printed_at": detail_printed, "retrieved_at": now.isoformat(),
                    "source_sha256": hashes, "statewide": state,
                    "absentee_change_since_dec6": state["absentee"] - baseline["statewide"]["absentee"],
                    "in_person_change_since_dec6": state["in_person"] - baseline["statewide"]["in_person"],
                    "districts": [{"district": k, **dict(v)} for k,v in districts.items()],
                    "parishes": [{"parish_code": k, "parish": name, **v} for k,(name,v) in sorted(parishes.items())]}
        snapshots.append(snapshot)
        output = {"election_date": baseline["election_date"], "baseline_reporting_period_end": baseline["reporting_period_end"],
                  "source_url": manifest["sources"]["statewide.xlsx"]["url"], "certified": False, "snapshots": snapshots}
        temp = OUT.with_suffix(".tmp")
        temp.write_text(json.dumps(output, indent=2) + "\n")
        temp.replace(OUT)

if __name__ == "__main__":
    main()
