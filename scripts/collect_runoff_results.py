"""Read the two December 2026 House returns published by the Louisiana Secretary of State."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import re
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ELECTION = "12/12/2026"
PORTAL = "https://voterportal.sos.la.gov/ElectionResults/ElectionResults/Data?blob="
FEEDS = ("ElectionDates.htm", "20261212/RacesCandidates_Multiparish.htm", "20261212/Votes_Multiparish.htm")
RACES = {
    "5": ("71423", {"129050": ('"Gabe" Firment (REP)', "63"), "129051": ('Patricia "Pat" Moore (DEM)', "66")}),
    "6": ("71424", {"129052": ("Chauna Banks (DEM)", "60"), "129053": ("Blake Miguez (REP)", "67")}),
}
CENTRAL = ZoneInfo("America/Chicago")


def find_one(rows, key, value):
    matches = [row for row in rows if row.get(key) == value]
    if len(matches) != 1:
        raise ValueError(f"Expected one official record for {key}={value}")
    return matches[0]


def count(value):
    if not re.fullmatch(r"\d{1,9}", str(value)):
        raise ValueError(f"Invalid official count {value!r}")
    return int(value)


def fetch(path):
    request = Request(PORTAL + path, headers={"Accept": "application/json", "User-Agent": "Civic Lens Data election results"})
    with urlopen(request, timeout=25) as response:
        return json.load(response)


def iso(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def results_time(raw, checked):
    if not raw or str(raw).startswith("1900-01-01"):
        return None
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        value = value.replace(tzinfo=CENTRAL)
    if value.astimezone(CENTRAL).date().isoformat() < "2026-12-12" or value > checked + timedelta(minutes=5):
        return None
    return iso(value)


def collect(dates, choices, returns, checked):
    election = find_one(dates["Dates"]["Date"], "ElectionDate", ELECTION)
    flag = election["ResultsOfficial"]
    if flag not in {"0", "1"}:
        raise ValueError("Unrecognized SOS official status")
    races = {}
    for district, (race_id, roster) in RACES.items():
        metadata = find_one(choices["Races"]["Race"], "ID", race_id)
        counts = find_one(returns["Races"]["Race"], "ID", race_id)
        if {c["ID"]: c["Desc"] for c in metadata["Choice"]} != {i: spec[0] for i, spec in roster.items()}:
            raise ValueError(f"SOS changed the District {district} candidate roster")
        if len(counts["Choice"]) != len(roster) or {c["ID"] for c in counts["Choice"]} != set(roster):
            raise ValueError(f"District {district} returns have missing or additional candidates")
        votes = {roster[c["ID"]][1]: count(c["VoteTotal"]) for c in counts["Choice"]}
        precincts = [count(counts[k]) for k in ("PrecinctsReporting", "PrecinctsExpected")]
        absentee = [count(counts[k]) for k in ("NumAbsenteeReporting", "NumAbsenteeExpected")]
        if not precincts[1] or precincts[0] > precincts[1] or absentee[0] > absentee[1]:
            raise ValueError(f"Inconsistent reporting counts for District {district}")
        if flag == "1" and (precincts[0] < precincts[1] or absentee[0] < absentee[1]):
            raise ValueError(f"Official designation arrived before complete District {district} returns")
        races[district] = {"precincts": precincts, "absentee": absentee, "votes": votes}
    return {
        "election": "2026-12-12",
        "checked": iso(checked),
        "updated": results_time(returns["Races"].get("VersionDateTime"), checked),
        "official": flag == "1",
        "races": races,
    }


def display_time(value):
    time = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(CENTRAL)
    return time.strftime("%B %-d, %Y at %-I:%M %p %Z")


def panel_html(snapshot, district):
    race = snapshot["races"][district]
    reported, expected = race["precincts"]
    absentee, units = race["absentee"]
    total = sum(race["votes"].values())
    started = total or reported or absentee
    label = "Official results" if snapshot["official"] else "Unofficial returns" if started else "Awaiting results"
    items = [f"<h4>{label}</h4>", f"<p>{reported:,} of {expected:,} precincts reporting.</p>"]
    if started:
        items.append(f"<p>{absentee:,} of {units:,} absentee reporting units included.</p>")
        rows = []
        for name, number in RACES[district][1].values():
            name = escape(name.rsplit(" (", 1)[0])
            votes = race["votes"][number]
            percent = f"{100 * votes / total:.1f}".removesuffix(".0") + "%" if total else "Unavailable"
            rows.append(f'<tr><th scope="row">{name}</th><td>{votes:,}</td><td>{percent}</td></tr>')
        items.append(f'<table class="runoff-vote-table"><caption class="sr-only">District {district} candidate votes</caption>'
                     '<thead><tr><th scope="col">Candidate</th><th scope="col">Votes</th><th scope="col">Share</th></tr></thead>'
                     + "<tbody>" + "".join(rows) + "</tbody></table>")
        if reported == expected and not snapshot["official"]:
            items.append("<p>All precincts reported. The state still lists these returns as unofficial.</p>")
    if snapshot["updated"]:
        items.append(f'<p class="runoff-stamp">State results update {display_time(snapshot["updated"])}.</p>')
    elif started:
        items.append('<p class="runoff-stamp">The state feed provides no results update time.</p>')
    items.append(f'<p class="runoff-stamp">State source checked {display_time(snapshot["checked"])}.</p>')
    items.append('<a href="https://voterportal.sos.la.gov/graphical">Official election results</a>')
    return "".join(items)


def update_html(html, snapshot):
    for district in RACES:
        pattern = rf'(<section id="runoff-status-{district}"[^>]*>).*?(</section>)'
        html, replacements = re.subn(pattern, lambda match: match[1] + panel_html(snapshot, district) + match[2], html, flags=re.S)
        if replacements != 1:
            raise ValueError(f"Expected exactly one District {district} results panel in the dashboard")
    return html


def write(path, contents):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as staging:
        staging.write(contents)
    Path(staging.name).replace(path)


def public_job_labels(snapshot):
    # Public job names remain readable without credentials or a repository write.
    labels = []
    for district, race in snapshot["races"].items():
        fields = ["Civic Lens", "20261212", district, snapshot["checked"], snapshot["updated"] or "na",
                  "official" if snapshot["official"] else "unofficial",
                  "/".join(map(str, race["precincts"])), "/".join(map(str, race["absentee"]))]
        fields.extend(f"{number}={votes}" for number, votes in sorted(race["votes"].items()))
        labels.append({"label": " | ".join(fields)})
    return {"include": labels}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="Reviewed local snapshot to create")
    parser.add_argument("--html", type=Path, help="Update these static race panels from the same source check")
    parser.add_argument("--github-output", type=Path, help="Expose this check to the read only publication workflow")
    args = parser.parse_args()
    if not args.snapshot and not args.github_output:
        parser.error("Provide --snapshot or --github-output")
    if args.html and not args.snapshot:
        parser.error("Use --html with --snapshot to keep both published views synchronized")
    with ThreadPoolExecutor(max_workers=3) as pool:
        dates, choices, returns = pool.map(fetch, FEEDS)
    snapshot = collect(dates, choices, returns, datetime.now(timezone.utc))
    html = update_html(args.html.read_text(), snapshot) if args.html else None
    if args.github_output:
        with args.github_output.open("a") as output:
            output.write("matrix=" + json.dumps(public_job_labels(snapshot), separators=(",", ":")) + "\n")
    if args.snapshot:
        write(args.snapshot, json.dumps(snapshot, indent=2) + "\n")
    if html is not None:
        write(args.html, html)


if __name__ == "__main__":
    main()
