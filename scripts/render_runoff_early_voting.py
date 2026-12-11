"""Render the December runoff statistics as accessible HTML from the verified release JSON."""
from datetime import date, datetime
from html import escape
import json
from pathlib import Path

from december_map import render_december_map, write_participation_layer
from district_explorer import render_district_explorer

ROOT = Path(__file__).resolve().parents[1]
DATA = "data/processed/early_voting_2026-12-12.json"
PARISH_CSV = "data/processed/early_voting_parishes_2026-12-12.csv"
DISTRICT_CSV = "data/processed/early_voting_districts_2026-12-12.csv"
ARCHIVE = "data/sources/20261207"
START = "<!-- December early voting begins -->"
END = "<!-- December early voting ends -->"
METHOD = [("in_person", "In person"), ("absentee", "Absentee")]
DEMOGRAPHICS = [
    ("Party registration", [
        ("democratic", "Democratic"), ("republican", "Republican"),
        ("no_party", "No party"), ("other_party", "Other parties"),
    ]),
    ("Race", [("white", "White"), ("black", "Black"), ("other_race", "Other")]),
    ("Sex recorded by the state", [
        ("female", "Female"), ("male", "Male"), ("sex_unallocated", "Unclassified"),
    ]),
]
GROUPS = [
    ("Voting method", METHOD),
    ("Military and overseas voters", [
        ("uocava_in", "Within the United States"), ("uocava_out", "Outside the United States"),
    ]),
    ("Voting assistance requested", [
        ("assistance_disability", "Disability"), ("assistance_literacy", "Literacy"),
    ]),
]


def full_date(value):
    return value.strftime("%B %d, %Y").replace(" 0", " ")


def breakdown(record, level=4):
    groups = []
    for title, fields in GROUPS:
        entries = []
        for field, label in fields:
            count = record[field]
            share = ""
            if title == "Voting method" and record["total"]:
                share = f" <small>({100 * count / record['total']:.1f}%)</small>"
            entries.append(f"<div><dt>{label}</dt><dd>{count:,}{share}</dd></div>")
        entries = "".join(entries)
        groups.append(f"<div><h{level}>{title}</h{level}><dl>{entries}</dl></div>")
    return '<div class="dec-breakdown">' + "".join(groups) + "</div>"


def demographic_tables(record):
    total = record["total"]
    tables = []
    for title, fields in DEMOGRAPHICS:
        if sum(record[key] for key, _ in fields) != total:
            raise ValueError(f"{title} counts do not reconcile to {total}")
        rows = []
        for key, label in fields:
            count = record[key]
            share = f"{100 * count / total:.2f}%" if total else "N/A"
            rows.append(
                f'<tr data-field="{key}"><th scope="row">{label}</th>'
                f'<td>{count:,}</td><td>{share}</td></tr>'
            )
        tables.append(
            f'<table><caption>{title}</caption>'
            '<thead><tr><th scope="col">Category</th><th scope="col">Ballots</th>'
            '<th scope="col">Share</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>'
        )
    return '<div class="dec-demographic-tables">' + "".join(tables) + '</div>'


def demographic_section(data, through):
    district_panels = []
    for district in data["districts"]:
        if int(district["district"]) not in (5, 6):
            continue
        number = int(district["district"])
        district_panels.append(
            f'<section data-district="{number}" aria-label="Congressional district {number} demographics">'
            f'<h4>District {number} · {district["total"]:,} ballots</h4>'
            f'{demographic_tables(district)}</section>'
        )
    total = data["statewide"]["total"]
    return f'''<section id="december-demographics" aria-labelledby="dec-demo-title">
<h3 id="dec-demo-title">Early voting by party, race and sex</h3>
<p class="dec-demo-intro">Statewide · {total:,} early and absentee ballots through {through}.</p>
{demographic_tables(data["statewide"])}
<p class="dec-demo-note">Each share uses all reported early and absentee ballots in the area shown. Party is the voter’s registered affiliation. The state reports sex as female or male. Unclassified is the difference between the total and those two counts.</p>
<details id="dec-district-demographics"><summary>See the breakdowns for congressional districts 5 and 6</summary>
<p>Each district table includes all early and absentee ballots cast by its residents across all contests.</p>
{"".join(district_panels)}</details>
<p class="dec-demo-links"><a href="#december-parish-profile">Find my parish breakdown</a> · <a href="{escape(data["source_url"], quote=True)}">Statewide source report</a> · <a href="{escape(data["detail_source_url"], quote=True)}">Detailed source workbook</a></p>
</section>'''


def parish_coverage(record):
    sample = '<a href="https://voterportal.sos.la.gov/sampleballot">Check my sample ballot by precinct</a>'
    if not record["has_election"]:
        note = "The Secretary of State lists no December 12 election in this parish."
        actions = '<a href="https://www.sos.la.gov/media/x2jfrc1e/louisiana-election-quick-facts.pdf">Official election notice</a>'
    elif not record["runoff_districts"]:
        note = "This parish has other contests or propositions. There is no U.S. House runoff here."
        actions = sample
    else:
        districts = record["runoff_districts"]
        all_districts = record["congressional_districts"]
        names = " and ".join(f"District {d}" for d in districts)
        if set(all_districts) - set(districts):
            division = " and ".join(str(d) for d in all_districts)
            note = f"This parish spans congressional districts {division}. Only addresses in {names} have a U.S. House runoff."
        else:
            note = f"The U.S. House runoff here is in {names}."
        if record["has_other_contests"]:
            note += " Other contests or propositions may also appear."
        race_links = [f'<a href="#house-district-{d}">District {d} candidates and results</a>' for d in districts]
        actions = " · ".join(race_links + [sample])
    return f'<div class="dec-record-coverage"><p>{note}</p><p>{actions}</p></div>'


def profile_picker(data):
    records = sorted(data["parishes"] + data["no_election"], key=lambda row: row["parish"])
    options = "".join(f'<option value="{escape(row["parish_code"])}">{escape(row["parish"])}</option>' for row in records)
    return f'''<section id="december-parish-profile" aria-labelledby="civic-profile-title" tabindex="-1">
<div class="civic-picker-row"><div><h2 id="civic-profile-title">Your December parish profile</h2>
<p id="dec-profile-intro">Choose a parish to see who voted early, which contests are on the ballot and how to make a voting plan.</p></div>
<div id="civic-picker-control" hidden><label for="civic-parish-select">Choose my parish</label>
<select id="civic-parish-select"><option value="">Select a parish</option>{options}</select></div></div>
<noscript><a href="#dec-parishes">Read the parish figures and ballot information</a></noscript>
<div id="dec-profile-content"></div>
<div id="dec-profile-ballot" hidden></div>
</section>'''


def parish_list(data, coverage):
    output = []
    all_places = sorted(data["parishes"] + data["no_election"], key=lambda row: row["parish"])
    for p in all_places:
        name = escape(p["parish"])
        code = escape(p["parish_code"])
        ballot = parish_coverage(coverage[code])
        open_link = f'<a class="dec-open-profile" data-open-parish="{code}" href="?parish={code}#dec-parish-{code}">Open {name} profile</a>'
        if "total" not in p:
            cell = f'<div class="dec-no-election" id="dec-parish-{code}" tabindex="-1"><span>{name}</span><span>No election</span></div>{ballot}{open_link}'
            total = ""
        else:
            total = str(p["total"])
            cell = (
                f'<details><summary aria-label="{name}, {p["total"]:,} ballots, view breakdown">'
                f'<span>{name}</span> <span>{p["total"]:,} ballots</span></summary>'
                f'<div id="dec-parish-{code}" tabindex="-1"><p><strong>{name}</strong> · {p["total"]:,} ballots through {full_date(date.fromisoformat(data["reporting_period_end"]))}.</p>'
                f'{demographic_tables(p)}{ballot}{open_link}{breakdown(p)}</div></details>'
            )
        output.append(f'<li data-parish="{name}" data-code="{code}" data-total="{total}">{cell}</li>')
    return "\n".join(output)


def district_table(districts):
    selected = [row for row in districts if int(row["district"]) in (5, 6)]
    if {int(row["district"]) for row in selected} != {5, 6} or len(selected) != 2:
        raise ValueError("Expected the two House runoff districts")
    rows = "".join(
        f'<tr><th scope="row"><a href="#house-district-{int(p["district"])}" '
        f'aria-label="See District {int(p["district"])} candidates">{int(p["district"])}</a></th>'
        f'<td>{p["in_person"]:,}</td>'
        f'<td>{p["absentee"]:,}</td><td>{p["total"]:,}</td></tr>'
        for p in sorted(selected, key=lambda row: int(row["district"]))
    )
    return f"""<div class="dec-districts"><h3>House runoff districts</h3>
<table><caption class="sr-only">Early and absentee ballots by congressional district</caption>
<thead><tr><th scope="col">District</th><th scope="col">In person</th><th scope="col">Absentee</th><th scope="col">Total</th></tr></thead>
<tbody>{rows}</tbody></table>
<p>Counts include all ballots from district residents, including voters who skipped the House race.</p>
<a href="{DISTRICT_CSV}" download>Download all district counts (CSV)</a></div>"""


def render(data):
    coverage = json.loads((ROOT / "data/processed/runoff_coverage_2026-12-12.json").read_text())["parishes"]
    if set(coverage) != {p["parish_code"] for p in data["parishes"] + data["no_election"]}:
        raise ValueError("The ballot coverage and participation reports must cover the same 64 parishes")
    printed = datetime.fromisoformat(data["report_printed_at"])
    stamp = full_date(printed) + printed.strftime(" at %I:%M:%S %p").replace("at 0", "at ") + " Central"
    through = full_date(date.fromisoformat(data["reporting_period_end"]))
    state = data["statewide"]
    figures = [("total", "Total ballots reported"), ("in_person", "In person"), ("absentee", "Absentee")]
    cards = "".join(f"<div><dt>{label}</dt><dd>{state[key]:,}</dd></div>" for key, label in figures)
    in_person_share = 100 * state["in_person"] / state["total"]
    absentee_share = 100 * state["absentee"] / state["total"]
    no_election = [p["parish"].removesuffix(" Parish") for p in data["no_election"]]
    if len(no_election) != 4:
        raise ValueError("Expected four parishes with no December election")
    missing = ", ".join(no_election[:-1]) + ", and " + no_election[-1]
    return f"""{START}
<section id="december-early" aria-labelledby="dec-title">
<h2 id="dec-title"><span id="december-early-voting">Statewide participation</span></h2>
<p class="dec-dateline"><span>Through <strong>{through}</strong></span><span>Published {printed:%B} {printed.day} · <a href="{escape(data["source_url"], quote=True)}">Louisiana Secretary of State</a></span></p>
<div class="dec-overview"><div class="dec-state"><dl class="dec-summary">{cards}</dl>
<div class="dec-method-bar" aria-hidden="true"><span style="width:{in_person_share:.4f}%"></span></div>
<p class="dec-method-caption"><span>{in_person_share:.1f}% in person</span><span>{absentee_share:.1f}% absentee</span></p>
<p>In person early voting ended December 5. The absentee count can grow as registrars receive more ballots.</p></div><section class="dec-sources" aria-labelledby="absentee-update-title"><h3 id="absentee-update-title">Absentee reporting updates</h3><p>December 6 baseline: 145,244 in person and 34,109 absentee. Newer cumulative reports are checked separately from the archived map and demographic tables below. Net changes may include corrections and are not a count of individual receipts since December 5.</p><p id="absentee-update-status" role="status">No newer verified report displayed. <a href="https://electionstatistics.sos.la.gov/Data/Early_Voting_Statistics/statewide/2026_1212_StatewideStats.xlsx">Official statewide workbook</a>.</p><div id="absentee-update-values"></div><p><a href="data/processed/absentee_updates_20261212.json">Download subsequent verified snapshots (when available)</a></p></section><script defer src="assets/absentee-updates.js"></script>
{district_table(data["districts"])}</div>
{demographic_section(data, through)}
{render_december_map(data)}
{render_district_explorer(data)}
<details class="dec-disclosure" id="gis-downloads"><summary>Use these maps in ArcGIS or QGIS</summary>
<p>For desktop use, unzip the GeoPackage to open the parish participation layer and both boundary plans in one file. The 2026 district layer includes reported ballots for each district portion of a parish.</p>
<p><a href="assets/gis/civic-lens-louisiana.gpkg.zip" download>Download three map layers (GeoPackage ZIP)</a> · <a href="assets/gis/civic-lens.webmap.json" download>Download the Esri Web Map definition (JSON)</a></p>
<p>In ArcGIS Online Map Viewer, choose <strong>Add layer from URL</strong> and paste the link for the layer you want. <a href="https://doc.esri.com/en/arcgis-online/latest/create-maps/add-layers-from-url.html">Esri instructions</a>.</p>
<ul><li><a href="data/processed/december_parish_participation.geojson">December parish participation layer</a></li>
<li><a href="data/processed/parish_districts_2026.geojson">2026 Act 2 boundaries with December participation</a></li>
<li><a href="data/processed/parish_districts_2024.geojson">2024 Act 2 historical boundaries</a></li></ul></details>
{profile_picker(data)}
<details class="dec-disclosure"><summary>Voting methods, military and overseas voters, and voting assistance</summary>
{breakdown(state, 3)}
<p class="fine">Voting method shares use all reported statewide early and absentee ballots. Military, overseas and assistance figures describe voters already included in that total.</p></details>
<details id="dec-parishes" class="dec-disclosure"><summary>Find early and absentee ballots in your parish</summary>
<p>The report covers {len(data["parishes"])} parishes. {escape(missing)} had no December election. Select a parish to see party registration, race, recorded sex and voting method. Shares use all reported early and absentee ballots in that parish. Unclassified counts ballots outside the two published sex columns.</p>
<div class="dec-controls" id="dec-controls" hidden>
<label for="dec-query">Find a parish<input type="search" id="dec-query" autocomplete="off" placeholder="Parish name or number"></label>
<label for="dec-sort">Order by<select id="dec-sort"><option value="name">Parish name</option><option value="total">Most ballots first</option></select></label>
</div>
<p class="dec-matches" id="dec-matches" role="status" aria-live="polite" aria-atomic="true"></p>
<ul id="dec-parish-list">{parish_list(data, coverage)}</ul>
</details>
<div class="dec-sources"><p><a href="{escape(data["source_url"], quote=True)}">Louisiana Secretary of State report</a> · Printed {stamp}.</p>
<details><summary>Download data and source files</summary><ul>
<li><a href="{ARCHIVE}/statewide.pdf">December 7 report (PDF)</a></li>
<li><a href="data/processed/early_voting_statewide_2026-12-12.csv" download>Download statewide counts (CSV)</a></li>
<li><a href="{PARISH_CSV}" download>Download parish counts (CSV)</a></li>
<li><a href="{escape(data["detail_source_url"], quote=True)}">Detailed parish workbook (XLSX)</a></li>
<li><a href="{DATA}" download>Download all counts (JSON)</a></li>
<li><a href="docs/DECEMBER_EARLY_20261207.md">Release notes and source definitions</a></li></ul></details></div>
</section>
{END}"""


def main():
    index = ROOT / "index.html"
    html = index.read_text(encoding="utf-8")
    data = json.loads((ROOT / DATA).read_text(encoding="utf-8"))
    write_participation_layer(data)
    body = render(data)
    if html.count(START) != 1 or html.count(END) != 1:
        raise ValueError("Could not identify exactly one December early voting section")
    a, final = html.split(START, 1)
    _, b = final.split(END, 1)
    updated = a + body + b
    if html != updated:
        index.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
