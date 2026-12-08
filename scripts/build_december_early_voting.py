"""Rebuild the December runoff participation JSON and CSVs from the archived SOS release.

Uses only the Python standard library. Run from any directory. All workbook totals,
source column headers, district codes and published geography must reconcile before
writing the dashboard data. Source files and their checksums live in data/sources/20261207.
"""

import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data/sources/20261207"
OUTPUT = ROOT / "data/processed"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
FIELDS = (
    "total", "white", "black", "other_race", "male", "female", "democratic",
    "republican", "no_party", "other_party", "uocava_in", "uocava_out",
    "in_person", "absentee", "assistance_disability", "assistance_literacy",
)
STATE_COLUMNS = "DEFGHIJKLMNOPQRS"
DETAIL_COLUMNS = "JKLMNOPQRSTUVWXY"
PARISH_LABEL = re.compile(r"^(.+)-(\d\d)$")
HEADERS = ["VOTES", "WHITE", "BLACK", "OTHER", "MALE", "FEMALE", "DEM",
           "REP", "NO PARTY", "OTH", "IN", "OUT", "INPER", "ABS", "D", "I"]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def workbook_sheets(path):
    """Yield the columns we need from the numeric and inline text cells of SOS sheets."""
    with ZipFile(path) as archive:
        names = [name for name in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)]
        for name in names:
            sheet = ET.fromstring(archive.read(name))
            rows = []
            for row in sheet.find(NS + "sheetData"):
                values = {}
                for cell in row.findall(NS + "c"):
                    column = re.match(r"[A-Z]+", cell.attrib["r"])[0]
                    if cell.get("t") == "inlineStr":
                        value = "".join(node.text or "" for node in cell.iter(NS + "t")).strip()
                    else:
                        value = cell.findtext(NS + "v", default="")
                        if value and cell.get("t", "n") == "n":
                            value = int(value)
                    if value != "":
                        values[column] = value
                if values:
                    rows.append(values)
            footer = sheet.findtext(f"{NS}headerFooter/{NS}oddFooter", default="")
            stamp = re.search(r"Print Date:\s*([\d/]+ [\d:]+ [AP]M)", footer)
            check(stamp, f"Missing print time in {path.name} {name}")
            local_time = datetime.strptime(stamp[1], "%m/%d/%Y %I:%M:%S %p")
            yield rows, local_time.replace(tzinfo=ZoneInfo("America/Chicago")).isoformat()


def counts(row, columns):
    values = {field: row.get(column) for field, column in zip(FIELDS, columns, strict=True)}
    check(all(type(v) is int and v >= 0 for v in values.values()), f"Invalid count in {row}")
    for group in [("in_person", "absentee"), ("white", "black", "other_race"),
                  ("democratic", "republican", "no_party", "other_party")]:
        check(sum(values[f] for f in group) == values["total"], f"Totals disagree for {group}: {row}")
    gap = values["total"] - values["male"] - values["female"]
    check(gap >= 0, f"Reported sex counts exceed the total: {row}")
    values["sex_unallocated"] = gap
    return values


def only(items, name):
    matches = list(items)
    check(len(matches) == 1, f"Expected exactly one {name}, found {len(matches)}")
    return matches[0]


def check_scope(rows, manifest):
    header = only((row["A"] for row in rows if "Election Date" in str(row.get("A"))), "report scope")
    election, cutoff = (re.search(key + r" (\d+/\d+/\d+)", header)[1] for key in ("Election Date", "End Date"))
    dates = tuple(datetime.strptime(value, "%m/%d/%Y").date().isoformat() for value in (election, cutoff))
    check(dates == (manifest["election_date"], manifest["reporting_period_end"]), f"Unexpected report: {header}")


def statewide_sheet(manifest):
    rows, timestamp = only(workbook_sheets(SOURCES / "statewide.xlsx"), "statewide worksheet")
    check_scope(rows, manifest)
    header = only((r for r in rows if r.get("A") == "PARISH"), "statewide header")
    check([header.get(c) for c in STATE_COLUMNS] == HEADERS, "Statewide columns changed")
    state = counts(only((r for r in rows if r.get("A") == "STATE TOTAL"), "state total"), STATE_COLUMNS)
    parishes = {}
    for row in rows:
        match = PARISH_LABEL.fullmatch(str(row.get("A", "")))
        if match:
            name, code = match.groups()
            check(code not in parishes, f"Duplicate statewide parish {code}")
            parishes[code] = (name, counts(row, STATE_COLUMNS))
    return state, parishes, timestamp


def reconcile_detail(manifest, state, parishes):
    districts = {district: Counter() for district in range(1, 7)}
    seen = set()
    timestamps = set()
    parish_districts = {}
    grand_sums = []
    num_rows = 0
    for rows, timestamp in workbook_sheets(SOURCES / "parish.xlsx"):
        timestamps.add(timestamp)
        check_scope(rows, manifest)
        header = only((r for r in rows if r.get("A") == "WD"), "parish header")
        expected = ["TOTVTE", "WHITE", "BLACK", "OTH", *HEADERS[4:]]
        check(header.get("D") == "CG" and [header.get(c) for c in DETAIL_COLUMNS] == expected, "Parish columns changed")
        numeric = [r for r in rows if type(r.get("J")) is int]
        grand = [r for r in numeric if r.get("A") == "Total"]
        if grand:
            check(len(numeric) == 1, "Extra numeric rows on the grand total sheet")
            grand_sums.append(counts(grand[0], DETAIL_COLUMNS))
            continue
        label = only((m for r in rows if (m := PARISH_LABEL.fullmatch(str(r.get("A", ""))))), "detail parish label")
        name, code = label.groups()
        check(code in parishes and code not in seen and name == parishes[code][0], f"Invalid parish sheet: {label[0]}")
        seen.add(code)
        subtotal = counts(only((r for r in numeric if r.get("A") == "SUM"), "parish subtotal"), DETAIL_COLUMNS)
        parts = {}
        accumulated = Counter()
        for row in numeric:
            if row.get("A") == "SUM":
                continue
            check(row.get("D") in {"01", "02", "03", "04", "05", "06"}, f"Unknown CG code: {row}")
            values = counts(row, DETAIL_COLUMNS)
            accumulated.update(values)
            district = int(row["D"])
            districts[district].update(values)
            parts.setdefault(district, Counter()).update(values)
            num_rows += 1
        parish_districts[code] = dict(sorted(parts.items()))
        check(sum(parts.values(), Counter()) == accumulated, f"Congressional portions differ for {name}")
        check(accumulated == subtotal == parishes[code][1], f"Detail totals differ for {name}")
    check(seen == parishes.keys(), "A statewide parish has no matching detail worksheet")
    check(only(grand_sums, "grand total") == state, "Statewide workbooks disagree")
    combined = Counter()
    for values in districts.values():
        combined.update(values)
    check(dict(combined) == state, "District totals differ from the statewide total")
    return districts, parish_districts, num_rows, only(timestamps, "detail report print time")


def normalize(name):
    return re.sub("[^A-Z]", "", name.upper().removesuffix(" PARISH"))


def write_csv(name, rows, fields, provenance):
    with (OUTPUT / name).open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=[*fields, *provenance], lineterminator="\n")
        writer.writeheader()
        writer.writerows({**row, **provenance} for row in rows)


def main():
    manifest = json.loads((SOURCES / "source_manifest.json").read_text())
    for filename, source in manifest["sources"].items():
        check(hashlib.sha256((SOURCES / filename).read_bytes()).hexdigest() == source["sha256"], f"Source hash changed: {filename}")
    state, parish_values, printed = statewide_sheet(manifest)
    district_values, parish_districts, details, parish_printed = reconcile_detail(manifest, state, parish_values)

    # Reuse the established SOS code to Census GEOID crosswalk, checking names independently.
    previous = json.loads((OUTPUT / "parish_participation_2026-11-03.json").read_text())
    crosswalk = {r["parish_code"]: r for r in previous["parishes"]}
    no_election = manifest["quick_facts_no_election"]
    check(len(crosswalk) == 64 and len(set(p["geoid"] for p in crosswalk.values())) == 64, "Invalid parish crosswalk")
    check(set(crosswalk) - set(parish_values) == set(no_election), "Parish coverage differs from Quick Facts")
    reported, excluded = [], []
    for code, row in sorted(crosswalk.items()):
        identity = {"parish_code": code, "geoid": row["geoid"], "parish": row["name"]}
        if code in no_election:
            check(normalize(row["name"]) == normalize(no_election[code]), "No election parish name mismatch")
            excluded.append({**identity, "status": "no_election"})
        else:
            name, values = parish_values[code]
            check(normalize(row["name"]) == normalize(name), f"Parish identity mismatch: {name}")
            reported.append({**identity, "status": "reported", **values})

    district_rows = [{"district": district, **dict(values)} for district, values in district_values.items()]
    election = manifest["election_date"]
    data = {
        "schema_version": 1,
        "status": "official_cumulative_participation",
        "certified": False,
        "election_date": election,
        "reporting_period_end": manifest["reporting_period_end"],
        "report_printed_at": printed,
        "detail_report_printed_at": parish_printed,
        "timezone": manifest["timezone"],
        "source_url": manifest["sources"]["statewide.pdf"]["url"],
        "detail_source_url": manifest["sources"]["parish.xlsx"]["url"],
        "source_manifest": "data/sources/20261207/source_manifest.json",
        "notes": manifest["notes"],
        "verification": {"participating_parishes": len(reported), "parishes_without_election": len(excluded),
                         "congressional_districts": len(district_rows), "source_detail_rows": details,
                         "reported_numeric_columns": len(FIELDS)},
        "statewide": state, "parishes": reported, "no_election": excluded, "districts": district_rows,
    }
    numeric_fields = [*FIELDS, "sex_unallocated"]
    # Blank CSV counts identify out of scope parishes. JSON exposes their status separately.
    all_parishes = sorted([*reported, *excluded], key=lambda p: p["parish_code"])
    provenance = {"election_date": election, "reporting_period_end": data["reporting_period_end"],
                  "report_printed_at": printed, "source_status": data["status"], "source_url": data["source_url"]}
    detail_provenance = {**provenance, "report_printed_at": parish_printed, "source_url": data["detail_source_url"]}
    portions = {
        **detail_provenance,
        "source_sha256": manifest["sources"]["parish.xlsx"]["sha256"],
        "scope": "Reported early and absentee ballots across all contests. Each portion uses the parish sheet and the official CG field. Missing portions have no published detail rows.",
        "parishes": dict(sorted(parish_districts.items())),
    }
    (OUTPUT / f"early_voting_parish_districts_{election}.json").write_text(
        json.dumps(portions, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    write_csv(f"early_voting_parishes_{election}.csv", all_parishes,
              ["parish_code", "geoid", "parish", "status", *numeric_fields], provenance)
    write_csv(f"early_voting_districts_{election}.csv", district_rows, ["district", *numeric_fields], detail_provenance)
    write_csv(f"early_voting_statewide_{election}.csv", [state], numeric_fields, provenance)
    (OUTPUT / f"early_voting_{election}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {state['total']:,} ballots, {details:,} detail rows, {len(reported)} reporting parishes and six districts.")


if __name__ == "__main__":
    main()
