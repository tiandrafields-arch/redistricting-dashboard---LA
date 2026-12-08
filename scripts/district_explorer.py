"""Render the district explorer and its accessible, static parish comparison."""
import json
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
PLANS = {
    2024: ("SB 8", "https://redist.legis.la.gov/2024_Files/2024CONGRESSACT2"),
    2026: ("SB 121", "https://redist.legis.la.gov/2026_Files/2026CONGRESSACT2"),
}
PORTION_FILE = "early_voting_parish_districts_2026-12-12.json"


def render_district_explorer(data):
    plans = {}
    for year in PLANS:
        features = json.loads((PROCESSED / f"parish_districts_{year}.geojson").read_text())["features"]
        plans[year] = {}
        for feature in features:
            prop = feature["properties"]
            plans[year].setdefault(prop["parish_code"], []).append(int(prop["district"]))
    portions = json.loads((PROCESSED / PORTION_FILE).read_text())
    if portions["reporting_period_end"] != data["reporting_period_end"]:
        raise ValueError("District portion counts and dashboard must cover the same date")
    records = sorted(data["parishes"] + data["no_election"], key=lambda row: row["parish"])
    if not all(set(plan) == {row["parish_code"] for row in records} for plan in plans.values()):
        raise ValueError("District plans and participation data must cover the same parishes")
    end = date.fromisoformat(data["reporting_period_end"])
    through = f"{end:%B} {end.day}, {end.year}"
    options, entries = [], []
    for row in records:
        code, name = row["parish_code"], escape(row["parish"])
        selected = ' selected' if code == "17" else ""
        options.append(f'<option value="{code}"{selected}>{name}</option>')
        districts = [", ".join(str(n) for n in sorted(plans[yr][code])) for yr in PLANS]
        total = row.get("total")
        counts = portions["parishes"].get(code, {})
        if total is not None and sum(part["total"] for part in counts.values()) != total:
            raise ValueError(f"District portion counts differ from the published total for {name}")
        if total is None and counts:
            raise ValueError(f"Unexpected district numbers for {name} without an election")
        total_text = f"{total:,}" if total is not None else "No December election"
        part_tags = []
        for number in sorted(plans[2026][code]) if total is not None else ():
            part = counts.get(str(number))
            if part is None:
                part_tags.append(f'<span>District {number} · No separate count published</span>')
                continue
            part_tags.append(
                f'<span data-district="{int(number)}" data-total="{part["total"]}" '
                f'data-in-person="{part["in_person"]}" data-absentee="{part["absentee"]}">'
                f'District {int(number)} · {part["total"]:,}</span>'
            )
        portions_text = "<br>".join(part_tags) or "No December election"
        entries.append(
            f'<tr data-code="{code}" data-total="{total if total is not None else ""}"><th scope="row">{name}</th>'
            f'<td>{districts[0]}</td><td>{districts[1]}</td><td>{total_text}</td><td>{portions_text}</td></tr>'
        )
    return f"""<section id="district-boundaries" class="dx" aria-labelledby="dx-title" data-through="{through}" tabindex="-1">
<h3 id="dx-title">Explore congressional district boundaries</h3>
<p>Choose a parish to see where the district line falls. Switch plans to compare 2024 and 2026 at the same location.</p>
<div class="dx-controls" id="dx-controls" hidden>
<label for="dx-parish">Parish<select id="dx-parish">{"".join(options)}</select></label>
<fieldset class="dx-plans"><legend>Congressional plan</legend>
<label><input type="radio" name="dx-year" value="2026" checked>2026 · Act 2 · SB 121</label>
<label><input type="radio" name="dx-year" value="2024">2024 · Act 2 · SB 8</label></fieldset></div>
<p id="dx-status" class="dx-status" role="status"></p>
<div class="dx-columns" id="dx-explorer" hidden>
<div class="dx-plot"><div id="dx-map" role="region" aria-label="Congressional district map. Use the district buttons to select a district."></div>
<button type="button" id="dx-reset">Fit parish to map</button>
<p id="dx-place-source" class="dx-place-source" hidden>City labels use <a href="https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_gaz_place_22.txt">2025 Census place reference points</a>. A city can span more than one district.</p></div>
<div class="dx-panel"><h4 id="dx-parish-title"></h4><p id="dx-change"></p>
<div id="dx-picks" role="group" aria-label="Select a district in this parish"></div>
<div id="dx-selection" aria-live="polite"></div></div></div>
<noscript><p>Open the parish table to compare district numbers and December ballot counts, or open either official plan for printable maps.</p></noscript>
<details id="dx-table"><summary>Compare all 64 parishes in a table</summary>
<p>2024 and 2026 columns list the districts in each parish. The last two columns show early and absentee participation for the December 12, 2026 election through {through}.</p>
<div class="dx-scroll" tabindex="0" role="region" aria-label="Parish comparison and December district portion counts"><table>
<caption class="sr-only">Official congressional district memberships and reported December early and absentee ballots</caption>
<thead><tr><th scope="col">Parish</th><th scope="col">2024 districts</th><th scope="col">2026 districts</th><th scope="col">Parishwide ballots</th><th scope="col">Ballots by district within parish</th></tr></thead>
<tbody>{"".join(entries)}</tbody></table></div></details>
<p class="dx-sources">Louisiana Legislature boundaries · <a href="{PLANS[2026][1]}">2026 plan and official maps</a> · <a href="{PLANS[2024][1]}">2024 plan and official maps</a>. December counts come from the <a href="{escape(data["detail_source_url"], quote=True)}">Secretary of State parish workbook</a>.</p>
<p class="dx-links"><a href="assets/briefs/congressional-district-5.pdf">District 5 brief (PDF)</a> · <a href="assets/briefs/congressional-district-6.pdf">District 6 brief (PDF)</a> · <a href="https://voterportal.sos.la.gov/sampleballot">Find my official sample ballot</a></p>
</section>"""
