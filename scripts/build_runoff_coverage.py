"""Build December parish ballot coverage from SOS House race rosters and Election Quick Facts.

Requires Python 3.9+ and pdftotext (Poppler). Run from any directory.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://voterportal.sos.la.gov/ElectionResults/ElectionResults/Data?blob="
DATA = ROOT / "data/processed"
NOV = "20261103"
DEC = "20261212"


def fetch(url):
    with urlopen(url, timeout=30) as response:
        content = response.read()
    return content, {"url": url, "sha256": sha256(content).hexdigest()}


def read_house_coverage(election, expected):
    raw, index = fetch(f"{BASE}{election}/RacesCandidates_Multiparish.htm")
    listing = json.loads(raw)["Races"]
    index["source_timestamp"] = listing["WriteTime"]
    houses = {}
    for race in listing["Race"]:
        if race["GeneralTitle"] == "U.S. Representative":
            match = re.search(r"(\d+)(?:st|nd|rd|th) Congressional District", race["SpecificTitle"])
            if match is None or int(match[1]) in houses:
                raise ValueError(f"Unrecognized or duplicate congressional race: {race['SpecificTitle']}")
            houses[int(match[1])] = race["ID"]
    if set(houses) != set(expected):
        raise ValueError(f"Unexpected congressional districts on {election}: {list(houses)}")

    def read_race(district):
        race_id = houses[district]
        raw, source = fetch(f"{BASE}{election}/StatsRace/Stats_{race_id}.htm")
        stats = json.loads(raw)["Stats"]
        parishes = [row["ParishValue"] for row in stats["ParishLevel"]["Parish"]]
        if stats["HighLevel"]["RaceID"] != race_id or len(set(parishes)) != len(parishes):
            raise ValueError(f"Invalid parish coverage for race {race_id}")
        source.update(district=district, race_id=race_id, source_timestamp=stats["WriteTime"])
        return district, set(parishes), source

    with ThreadPoolExecutor(max_workers=4) as pool:
        races = list(pool.map(read_race, sorted(houses)))
    return {d: p for d, p, _ in races}, {"race_list": index, "race_parish_lists": [s for _, _, s in races]}


def normalize(name):
    return re.sub(r"[^a-z]", "", name.lower())


def read_quick_facts(names):
    manifest = json.loads((ROOT / "data/sources/20261207/source_manifest.json").read_text())
    record = manifest["sources"]["quick_facts.pdf"]
    pdf, source = fetch(record["url"])
    if source["sha256"] != record["sha256"]:
        raise ValueError("Quick Facts has changed since the reviewed December 12 edition")
    text = subprocess.run(["pdftotext", "-raw", "-", "-"], input=pdf, stdout=subprocess.PIPE, check=True).stdout.decode()
    text = " ".join(text.split())
    block = text.split("POLLS CLOSE: 8 PM ", 1)[1].split(" IMPORTANT DATES FOR THIS ELECTION", 1)[0]
    groups = re.findall(r"(\d+) parishes will have (.*?): (.*?)(?= \d+ parishes will have |$)", block)
    modes = {
        "local runoffs and/or propositions": (False, True),
        "local runoffs and/or propositions, as well as U.S. House of Representatives runoffs": (True, True),
        "U.S. House of Representatives runoffs only": (True, False),
        "no elections": (False, False),
    }
    statuses = {}
    for count, caption, places in groups:
        flags = modes[caption]
        entries = [normalize(s.removeprefix("and ")) for s in places.split(", ")]
        if len(entries) != int(count):
            raise ValueError(f"Quick Facts parish count mismatch for {caption}")
        for name in entries:
            code = names[name]
            if code in statuses:
                raise ValueError(f"Duplicate parish in Quick Facts: {name}")
            statuses[code] = flags
    if len(groups) != 4 or set(statuses) != set(names.values()):
        raise ValueError("Quick Facts must cover all 64 parishes in four ballot categories")
    source["title"] = "December 12, 2026 Election Quick Facts"
    return statuses, source


def main():
    geography = json.loads((DATA / "early_voting_2026-12-12.json").read_text())
    names = {p["parish_code"]: p["parish"].removesuffix(" Parish") for p in geography["parishes"] + geography["no_election"]}
    scopes, facts_source = read_quick_facts({normalize(n): c for c, n in names.items()})
    november, nov_source = read_house_coverage(NOV, range(1, 7))
    december, dec_source = read_house_coverage(DEC, (5, 6))
    if set.union(*november.values()) != set(names) or any(december[d] != november[d] for d in december):
        raise ValueError("November and December congressional race geographies disagree")
    parishes = {}
    for code in sorted(names):
        districts = [d for d, codes in november.items() if code in codes]
        runoffs = [d for d, codes in december.items() if code in codes]
        has_house, has_other = scopes[code]
        if has_house != bool(runoffs):
            raise ValueError(f"House race coverage disagrees with Quick Facts in {names[code]}")
        parishes[code] = {
            "name": names[code], "congressional_districts": districts, "runoff_districts": runoffs,
            "has_election": has_house or has_other, "has_other_contests": has_other,
        }
    output = {
        "election_date": "2026-12-12",
        "sources": {"election_guide": facts_source, "december_runoffs": dec_source, "november_primary": nov_source},
        "method": "Each congressional race's official ParishLevel roster supplies parish membership. The same cycle's November six House races establish other congressional districts in split parishes. The December guide independently verifies House, other contest and no election coverage. These are parish coverage records; individual ballots depend on precinct and address.",
        "parishes": parishes,
    }
    dest = DATA / "runoff_coverage_2026-12-12.json"
    with NamedTemporaryFile(mode="w", dir=DATA, delete=False, encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)
        file.write("\n")
    Path(file.name).replace(dest)


if __name__ == "__main__":
    main()
