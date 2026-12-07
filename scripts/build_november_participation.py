"""Build the revised November 3 participation series from four preserved SOS workbooks.

Run with Python 3 and openpyxl. The original November 4 release remains the
source for historical Senate contest votes and geographic identifiers.
"""
import csv
import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
SOURCES = ROOT / "data" / "sources" / "20261207" / "november"
OLD = DATA / "parish_participation_2026-11-03.json"
OUTPUT = DATA / "parish_participation_2026-11-03_revised"
BASE = "https://electionstatistics.sos.la.gov/Data/"
FILES = {
    "early_statewide": "Early_Voting_Statistics/statewide/2026_1103_StatewideStats.xlsx",
    "early_parish": "Early_Voting_Statistics/parish/2026_1103_ParishStats.xlsx",
    "post_statewide": "Post_Election_Statistics/statewide/2026_1103_sta.xlsx",
    "post_parish": "Post_Election_Statistics/parish/2026_1103_par.xlsx",
}
RACES = ("white", "black", "other")
PARTIES = ("democratic", "republican", "no_party", "other")
POST_PARTIES = ("democratic", "republican", "other_parties")
WIDTH = 16


def file_path(key):
    return SOURCES / Path(FILES[key]).name


def read_book(key):
    return load_workbook(file_path(key), read_only=True, data_only=True)


def source(key):
    path = file_path(key)
    with ZipFile(path) as workbook:
        xml = ElementTree.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
        footer = xml.find(".//{*}oddFooter").text
    printed = re.search(r"Print Date: ([\d/: ]+(?:AM|PM))", footer).group(1)
    return {"url": BASE + FILES[key], "file": path.relative_to(ROOT).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "printed_local": printed}


def require(test, message):
    if not test:
        raise ValueError(message)


def columns_total(rows):
    return tuple(map(sum, zip(*rows, strict=True)))


def early_record(counts):
    total, white, black, other, male, female, dem, rep, noparty, othparty, inside, outside, person, absentee, asstd, assti = counts
    require(all(type(value) is int and value >= 0 for value in counts), "Invalid early count")
    require(total == white + black + other == dem + rep + noparty + othparty == person + absentee,
            "Inconsistent early totals")
    require(male + female <= total, "Inconsistent early sex totals")
    return {
        "total": total, "in_person": person, "absentee": absentee,
        "race": dict(zip(RACES, (white, black, other))),
        "sex": {"male": male, "female": female, "unallocated": total - male - female},
        "party": dict(zip(PARTIES, (dem, rep, noparty, othparty))),
        "uocava": {"in": inside, "out": outside},
        "assistance": {"D": asstd, "I": assti},
    }


def early_data():
    statewide = read_book("early_statewide")
    rows = list(statewide.active.values)
    statewide.close()
    require("End Date 11/9/2026" in rows[4][0] and "11/03/2026" in rows[4][0],
            "Wrong early report period")
    parishes = {r[0][-2:]: tuple(r[3:19]) for r in rows if r and re.fullmatch(r".+-\d\d", str(r[0]))}
    total = next(tuple(r[3:19]) for r in rows if r and r[0] == "STATE TOTAL")
    require(len(parishes) == 64 and columns_total(parishes.values()) == total, "Early statewide crosscheck")
    details = read_book("early_parish")
    by_district = defaultdict(list)
    seen = set()
    grand_total = None
    n = 0
    for sheet in details:
        rows = list(sheet.values)
        require("Vote End Date 11/9/2026" in rows[4][0] and "11/03/2026" in rows[4][0],
                "Wrong early detail period")
        require(tuple(str(x).strip() for x in rows[10][3:4] + rows[10][9:25]) ==
                ("CG", "TOTVTE", "WHITE", "BLACK", "OTH", "MALE", "FEMALE", "DEM", "REP",
                 "NO PARTY", "OTH", "IN", "OUT", "INPER", "ABS", "D", "I"), "Early detail columns changed")
        if rows[-1][0] == "Total":
            require(grand_total is None, "More than one statewide detail total")
            grand_total = tuple(rows[-1][9:25])
            continue
        code = rows[11][0][-2:]
        require(code in parishes and code not in seen, f"Unexpected parish code {code}")
        seen.add(code)
        values = []
        for row in rows[12:]:
            if row and len(row) >= 25 and type(row[9]) is int and row[0] != "SUM":
                counts = tuple(row[9:25])
                early_record(counts)
                district = int(row[3])
                require(1 <= district <= 6, "Unassigned early congressional district")
                by_district[district].append(counts)
                values.append(counts)
                n += 1
        require(rows[-1][0] == "SUM" and columns_total(values) == tuple(rows[-1][9:25]) == parishes[code],
                f"Early detail crosscheck for {code}")
    details.close()
    districts = {k: columns_total(v) for k, v in by_district.items()}
    require(seen == set(parishes) and columns_total(districts.values()) == grand_total == total,
            "Early district or parish totals mismatch")
    return early_record(total), {k: early_record(v) for k, v in parishes.items()}, {
        k: early_record(v) for k, v in districts.items()}, n


def post_blocks(rows, pattern):
    out = {}
    for i, row in enumerate(rows):
        if len(row) <= 3 or not str(row[3]).isdigit():
            continue
        label = str(row[1]).strip()
        if not re.fullmatch(pattern, label):
            continue
        require(rows[i+1][1] == "# VOTING" and rows[i+2][1] == "% VOTING", f"No totals for {label}")
        require(label not in out, f"Duplicate post election row {label}")
        reg, voted = (tuple(map(int, r[3:19])) for r in (row, rows[i+1]))
        rates = tuple(Decimal(s) for s in rows[i+2][3:19])
        for values in (reg, voted):
            require(len(values) == WIDTH and all(v >= 0 for v in values), f"Invalid counts for {label}")
            require(values[0] == sum(values[4::4]), f"Post election party totals for {label}")
            for j in range(0, WIDTH, 4):
                require(values[j] == sum(values[j+1:j+4]), f"Post election race totals for {label}")
        for r, v, pct in zip(reg, voted, rates):
            require(v <= r, f"Post election denominator for {label}")
            calc = (Decimal(100*v)/Decimal(r)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP) if r else 0
            require(calc == pct, f"Post election percentage for {label}")
        out[label] = (reg, voted, rates)
    return out


def post_record(block):
    reg, voted, rates = block
    def at(i):
        return {"registered": reg[i], "voted": voted[i], "turnout_pct": float(rates[i])}
    result = at(0)
    result["race"] = {key: at(i) for i, key in enumerate(RACES, 1)}
    result["party"] = {}
    for group, i in zip(POST_PARTIES, [4, 8, 12]):
        result["party"][group] = {**at(i), "race": {
            key: at(i+j) for j, key in enumerate(RACES, 1)}}
    return result


def post_data():
    statewide = read_book("post_statewide")
    require("11/03/2026" in next(statewide.worksheets[0].iter_rows(min_row=5, max_row=5, values_only=True))[0],
            "Wrong post election date")
    state = post_blocks(list(statewide.worksheets[0].values), r"STATE|PAR \d{2}")
    total = state.pop("STATE")
    parishes = {k[-2:]: v for k, v in state.items()}
    district_rows = post_blocks(list(statewide.worksheets[1].values), r"CONG \d{2}")
    districts = {int(k[-2:]): v for k, v in district_rows.items()}
    statewide.close()
    require(len(parishes) == 64 and len(districts) == 6, "Post election geographic coverage")
    for i in (0, 1):
        require(columns_total(b[i] for b in parishes.values()) == columns_total(b[i] for b in districts.values())
                == total[i], "Post election totals mismatch")
    parish_book = read_book("post_parish")
    seen = set()
    for sheet in parish_book:
        rows = list(sheet.values)
        require("Election Date 11/03/2026" in rows[4][0], "Unexpected parish post election date")
        parish = post_blocks(rows, r"PAR \d\d")
        require(len(parish) == 1, "Missing post election parish control")
        label, block = next(iter(parish.items()))
        code = label[-2:]
        require(code not in seen and parishes[code] == block, f"Post election parish crosscheck {code}")
        seen.add(code)
    parish_book.close()
    require(seen == set(parishes), "Incomplete parish crosscheck")
    return post_record(total), {k: post_record(v) for k, v in parishes.items()}, {
        k: post_record(v) for k, v in districts.items()}


def write_csv(data):
    # Retain the existing parish spreadsheet columns, then add the revised fields.
    previous = next(csv.reader(OLD.with_suffix(".csv").read_text().splitlines()))
    headings = previous + ["Democratic early ballots", "Republican early ballots", "No party early ballots",
                           "Other party early ballots", "UOCAVA IN", "UOCAVA OUT", "Assistance D", "Assistance I",
                           "All election voters", "All election registered", "All election turnout percent",
                           "Early report end", "Post election report date", "Post election source"]
    with OUTPUT.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headings)
        for p in data["parishes"]:
            e, s, full = p["early"], p["results"], p["post_election"]
            writer.writerow([p["name"], p["parish_code"], s["votes"], s["qualified"], s["turnout_pct"],
                             s["precincts_reporting"], s["precincts_expected"], e["total"], e["in_person"],
                             e["absentee"], *e["race"].values(), *e["sex"].values(), data["results_source"]["url"],
                             data["early_source"]["url"], *e["party"].values(), *e["uocava"].values(),
                             *e["assistance"].values(), full["voted"], full["registered"], full["turnout_pct"],
                             data["early_source"]["reporting_period_end"], data["post_election_source"]["date_created"],
                             data["post_election_source"]["url"]])


def main():
    data = json.loads(OLD.read_text())
    early, early_parishes, early_districts, detail_count = early_data()
    post, post_parishes, post_districts = post_data()
    data["release"] = "20261207-november"
    data["early_source"] = {
        "url": BASE + FILES["early_statewide"], "printed_at_local": "2026-11-10T03:10:06-06:00",
        "printed_label": "November 10, 2026 at 3:10:06 a.m. Central", "date_created": "2026-11-10",
        "reporting_period_end": "2026-11-09", "status": "Official SOS early voting statistical report",
        "coverage": "Early in person and absentee ballots", "detail_rows_checked": detail_count,
        "workbooks": [source("early_statewide"), source("early_parish")],
    }
    data["post_election_source"] = {
        "url": BASE + FILES["post_statewide"], "date_created": "2026-11-14",
        "status": "Official SOS post election participation statistics after registrar audits",
        "methods_url": "https://www.sos.la.gov/elections-voting/election-results-statistics",
        "scope": "All voting methods. Active and inactive registration. Party and race categories follow the post election report.",
        "workbooks": [source("post_statewide"), source("post_parish")],
    }
    data["availability"] = {
        "full_election_demographics": True, "post_election_statistics_available": True,
        "audited_participation_available": True,
        "post_election_demographics": ["race", "party"], "post_election_method_breakdown": False,
        "post_election_sex_breakdown": False,
        "explanation": "The November 14 SOS post election workbooks report full election participation by race and party. "
                       "The November 10 early voting workbooks provide the separate early and absentee figures by method, race, sex and party.",
    }
    for group, prefix in [("early_source", "11/10/2026 "), ("post_election_source", "11/14/2026 ")]:
        require(all(s["printed_local"].startswith(prefix) for s in data[group]["workbooks"]),
                "Unexpected source edition for " + group)
    data["statewide"].update(early=early, post_election=post)
    for p in data["parishes"]:
        p.update(early=early_parishes[p["parish_code"]], post_election=post_parishes[p["parish_code"]])
    data["districts"] = [{"district": i, "early": early_districts[i], "post_election": post_districts[i]}
                         for i in sorted(early_districts)]
    OUTPUT.with_suffix(".json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    write_csv(data)


if __name__ == "__main__":
    main()
