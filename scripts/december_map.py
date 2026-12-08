"""Progressively enhanced parish map of the current December participation report."""
from datetime import date
from functools import lru_cache
from html import escape
import json
from math import cos, radians
from pathlib import Path

GEOGRAPHY = Path(__file__).resolve().parents[1] / "data/louisiana_parishes_2026.geojson"
METHODS = {
    "total": ("All reported ballots", (500, 1500, 5000, 10000)),
    "in_person": ("In person ballots", (500, 1500, 5000, 10000)),
    "absentee": ("Absentee ballots", (100, 300, 750, 2000)),
}

# Thresholds are expressed in ballots. Rare categories use smaller bins.
DEMOGRAPHIC_MEASURES = {
    "Party registration": {
        "democratic": ("Democratic", (100, 500, 1500, 5000)),
        "republican": ("Republican", (100, 500, 1500, 5000)),
        "no_party": ("No party", (50, 200, 750, 2000)),
        "other_party": ("Other parties", (1, 5, 15, 50)),
    },
    "Race": {
        "white": ("White", (100, 500, 1500, 5000)),
        "black": ("Black", (100, 500, 1500, 5000)),
        "other_race": ("Other race", (10, 50, 150, 500)),
    },
    "Recorded sex": {
        "female": ("Female", (100, 500, 1500, 5000)),
        "male": ("Male", (100, 500, 1500, 5000)),
        "sex_unallocated": ("Unclassified", (1, 2, 5, 10)),
    },
}
MEASURE_GROUPS = {"Voting method": METHODS, **DEMOGRAPHIC_MEASURES}
MEASURES = {key: spec for group in MEASURE_GROUPS.values() for key, spec in group.items()}
GIS_PARISH = "data/processed/december_parish_participation.geojson"


def write_participation_layer(data):
    """Join the verified measures to the same parish polygons used by the web map."""
    boundaries = json.loads(GEOGRAPHY.read_text())
    records = {r["geoid"]: r for r in data["parishes"] + data["no_election"]}
    if len(boundaries["features"]) != 64 or {f["properties"]["GEOID"] for f in boundaries["features"]} != records.keys():
        raise ValueError("Parish geometry and participation codes must agree")
    for feature in boundaries["features"]:
        row = records[feature["properties"]["GEOID"]]
        props = {k: row[k] for k in ("geoid", "parish", "parish_code", "status")}
        props.update(election_date=data["election_date"], through=data["reporting_period_end"],
                     published=data["report_printed_at"][:10], source=data["source_url"])
        for key in MEASURES:
            value = row.get(key)
            props[key] = value
            if key != "total":
                props[key + "_pct"] = round(100 * value / row["total"], 4) if row.get("total") else None
        feature["properties"] = props
    path = GEOGRAPHY.parents[1] / GIS_PARISH
    path.write_text(json.dumps(boundaries, separators=(",", ":")) + "\n", encoding="utf-8")



def polygon_rings(geometry):
    if geometry["type"] == "Polygon":
        return geometry["coordinates"]
    if geometry["type"] == "MultiPolygon":
        return [ring for part in geometry["coordinates"] for ring in part]
    raise ValueError("Expected parish polygons")


@lru_cache(maxsize=1)
def draw_geometry():
    features = json.loads(GEOGRAPHY.read_text())["features"]
    rings = {f["properties"]["GEOID"]: polygon_rings(f["geometry"]) for f in features}
    points = [p for shape in rings.values() for ring in shape for p in ring]
    west = min(x for x, _ in points)
    east = max(x for x, _ in points)
    south = min(y for _, y in points)
    north = max(y for _, y in points)
    lon_scale = cos(radians((north + south) / 2))
    scale = 530 / ((east - west) * lon_scale)
    height = round((north - south) * scale) + 12
    shapes = {}
    for geoid, shape in rings.items():
        subpaths = []
        for ring in shape:
            coords = []
            for x, y in ring:
                # Round to the map's display resolution to keep the page small.
                coord = f"{round((x-west)*lon_scale*scale)+6},{round((north-y)*scale)+6}"
                if not coords or coord != coords[-1]:
                    coords.append(coord)
            if len(set(coords)) >= 3:
                subpaths.append("M" + " ".join(coords) + "Z")
        if not subpaths:
            raise ValueError(f"Missing visible geometry for {geoid}")
        shapes[geoid] = "".join(subpaths)
    return f"0 0 542 {height}", shapes


def legend(cuts):
    levels = [f"Under {cuts[0]:,}", *(f"{a:,} to {b-1:,}" for a, b in zip(cuts, cuts[1:])), f"{cuts[-1]:,} or more"]
    return "".join(f'<li><i class="dm-band-{i}" aria-hidden="true"></i><span>{label}</span></li>' for i, label in enumerate(levels))


def render_december_map(data):
    rows = sorted(data["parishes"] + data["no_election"], key=lambda r: r["parish"])
    viewbox, shapes = draw_geometry()
    if len(rows) != 64 or {r["geoid"] for r in rows} != set(shapes):
        raise ValueError("December data must match all 64 parish geometries")
    cuts = MEASURES["total"][1]
    links = []
    for r in rows:
        name, code = escape(r["parish"]), escape(r["parish_code"])
        attrs = f'data-code="{code}" data-name="{name}"'
        if r["status"] == "no_election":
            band, label = "dm-none", f"{name}, no December election"
        else:
            if r["in_person"] + r["absentee"] != r["total"]:
                raise ValueError(f"December ballot counts disagree for {name}")
            band = f'dm-band-{sum(r["total"] >= t for t in cuts)}'
            label = f'{name}, {r["total"]:,} total ballots'
            attrs += "".join(f' data-{key.replace("_","-")}="{int(r[key])}"' for key in MEASURES)
        links.append(f'<a {attrs} href="?parish={code}#dec-parish-{code}" aria-label="{label}"><title>{label}</title>'
                     f'<path class="{band}" d="{shapes[r["geoid"]]}"/></a>')
    rank = sorted(data["parishes"], key=lambda r: (-r["total"], r["parish"]))[:3]
    top = "".join(f'<li><a data-open-parish="{r["parish_code"]}" href="?parish={r["parish_code"]}#dec-parish-{r["parish_code"]}">{escape(r["parish"])}</a>'
                  f'<strong>{r["total"]:,}</strong></li>' for r in rank)
    through = date.fromisoformat(data["reporting_period_end"])
    printed = date.fromisoformat(data["report_printed_at"][:10])
    fmt = lambda d: f"{d:%B} {d.day}, {d.year}"
    groups = []
    for group, measures in MEASURE_GROUPS.items():
        options = "".join(
            f'<option value="{key}" data-cuts="{",".join(map(str, cuts))}">{label}</option>'
            for key, (label, cuts) in measures.items()
        )
        groups.append(f'<optgroup label="{group}">{options}</optgroup>')
    options = "".join(groups)
    table_rows = []
    for row in rows:
        code, name = row["parish_code"], escape(row["parish"])
        cells = (f'<td>{row["in_person"]:,}</td><td>{row["absentee"]:,}</td><td>{row["total"]:,}</td>'
                 if "total" in row else '<td colspan="3">No December election</td>')
        table_rows.append(f'<tr data-code="{code}"><th scope="row"><a data-open-parish="{code}" '
                          f'href="?parish={code}#dec-parish-{code}">{name}</a></th>{cells}</tr>')
    return f"""<section class="dm" id="december-parish-map" aria-labelledby="dm-heading">
<div class="dm-heading"><div><h3 id="dm-heading">December ballots by parish</h3>
<p>Choose a voting method, registered party, race or recorded sex. Compare the number of ballots or the share of all early and absentee ballots in each parish through {fmt(through)}.</p></div>
<div id="dm-controls" hidden><label for="dm-measure">Show on map<select id="dm-measure">{options}</select></label>
<label for="dm-units">Display<select id="dm-units"><option value="count">Ballot count</option><option value="share">Share of parish ballots</option></select></label></div></div>
<div class="dm-layout"><div class="dm-plot">
<svg id="dm-svg" viewBox="{viewbox}" aria-labelledby="dm-svg-title dm-svg-desc" role="group"><title id="dm-svg-title">Louisiana parish map of December ballots</title>
<desc id="dm-svg-desc">Darker areas show more ballots. Stripes mark parishes without a December election. Select a parish to see its figures.</desc>
<defs><pattern id="dm-no-election" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="white"/><path d="M-1 1L1 -1 M0 6L6 0 M5 7L7 5" stroke="#758493" stroke-width="1.3"/></pattern></defs>
<g id="dm-shapes">{"".join(links)}</g></svg></div>
<div class="dm-side"><div class="dm-key"><h4 id="dm-legend-title">All reported ballots</h4>
<ul id="dm-legend">{legend(cuts)}<li><i class="dm-none" aria-hidden="true"></i><span>No December election</span></li></ul></div>
<div id="dm-detail"><h4>Highest ballot counts</h4><ol class="dm-ranking">{top}</ol></div>
<a href="#dec-parishes" class="dm-all">Browse all 64 parishes</a></div></div>
<details class="dm-table"><summary>Compare all parishes in a table</summary><table><caption id="dm-table-title">All reported ballots by parish</caption>
<thead><tr><th scope="col">Parish</th><th id="dm-table-measure" scope="col">In person</th><th id="dm-table-share" scope="col">Absentee</th><th scope="col">All ballots</th></tr></thead>
<tbody id="dm-table-body">{"".join(table_rows)}</tbody></table></details>
<p class="dm-source"><a href="{GIS_PARISH}">Download the parish map and voting data (GeoJSON)</a> · <a href="{escape(data["source_url"],quote=True)}">Louisiana Secretary of State report</a> · Published {fmt(printed)}. Counts cover every contest on participating voters’ ballots. <a href="data/boundary_source.json">2026 parish boundaries from the U.S. Census Bureau</a>.</p>
</section>"""
