"""Build two parish by congressional district layers from legislative shapefiles.

Requires Python, pyshp 2.x, shapely 2.1+, pyproj 3.x and the pdftotext utility.
From the repository root: python scripts/build_district_geography.py --cache-dir /tmp/congress
The cache holds official downloads, each pinned to a SHA256 in the source manifest.
"""
import argparse
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import shapefile
from pyproj import Transformer
from shapely import coverage_is_valid, coverage_simplify, intersection, make_valid, normalize, orient_polygons, set_precision, union_all
from shapely.geometry import MultiPolygon, Point, mapping, shape
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed"
MANIFEST = ROOT / "data/sources/congressional_plans/source_manifest.json"
TO_METRES = Transformer.from_crs(4269, 5070, always_xy=True).transform
TO_WGS = Transformer.from_crs(5070, 4326, always_xy=True).transform
# The original sources all use NAD83 geographic. Snap submeter artifacts at overlay.
OVERLAY_GRID = 0.000001
DISPLAY_TOLERANCE_M = 125


def require(test, message):
    if not test:
        raise ValueError(message)


def verify(file, expected):
    require(hashlib.sha256(file.read_bytes()).hexdigest() == expected,
            f"Unexpected content for {file}. Review the source and its version before rebuilding.")


def load_source(cache, filename, record):
    path = cache / filename
    if not path.exists():
        with urlopen(Request(record["url"], headers={"User-Agent": "Civic Lens Data"}), timeout=90) as response:
            data = response.read()
        require(hashlib.sha256(data).hexdigest() == record["sha256"], f"Changed official source: {filename}")
        path.write_bytes(data)
    verify(path, record["sha256"])
    return path


def parish_key(name):
    return re.sub("[^a-z]", "", name.casefold().removesuffix(" parish"))


def read_roster(pdf, lookup):
    """Use district report membership and its 2020 population subtotals as independent checks."""
    lines = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True).splitlines()
    result = defaultdict(set)
    current = None
    totals = {}
    district_sum = 0
    for line in lines:
        start = re.fullmatch(r"District ([1-6])", line.strip())
        if start:
            if current is None:
                district_sum = 0
            else:
                require(current == int(start[1]), "A district subtotal is missing")
            current = int(start[1])
            continue
        if current is None:
            continue
        end = re.match(r"District ([1-6])\s+([\d,]+)", line.strip())
        if end:
            require(int(end[1]) == current and district_sum == int(end[2].replace(",", "")),
                    f"Incomplete parish roster for district {current} in {pdf}")
            totals[current] = district_sum
            current = None
            continue
        parish = re.match(r"^\s*\*?([A-Za-z][A-Za-z.' ]*?)\s+([0-9][0-9,]*)\s", line)
        if parish:
            # The PDF wraps St. John the Baptist onto a second line.
            key = parish_key(parish[1])
            geoid = lookup.get("stjohnthebaptist" if key == "stjohnthe" else key)
            if geoid is None:  # Repeated column headers at a page break.
                continue
            require(current not in result[geoid], f"Duplicate parish in the roster: {parish[1]}")
            result[geoid].add(current)
            district_sum += int(parish[2].replace(",", ""))
    require(set(result) == set(lookup.values()) and len(totals) == 6 and sum(totals.values()) == 4657757,
            f"Roster does not reconcile to 64 parishes and Louisiana's 2020 Census: {pdf}")
    return result


def polygons(g):
    """Retain area geometry after validating boundaries or intersecting touching features."""
    if g.geom_type == "Polygon":
        return g
    if g.geom_type == "MultiPolygon":
        return g
    parts = [polygons(part) for part in getattr(g, "geoms", ()) if "Polygon" in part.geom_type]
    return union_all(parts) if parts else MultiPolygon([])


def native(g):
    g = shape(g.__geo_interface__)
    return set_precision(polygons(g if g.is_valid else make_valid(g)), OVERLAY_GRID)


def parish_shapes(source):
    path = ROOT / source["file"]
    for ext in ("shp", "dbf", "shx", "prj"):
        verify(path.with_suffix("." + ext), source[ext + "_sha256"])
    parts = defaultdict(list)
    with shapefile.Reader(str(path)) as reader:
        for rec in reader.iterShapeRecords(fields=["STATEFP20", "COUNTYFP20"]):
            parts[rec.record.STATEFP20 + rec.record.COUNTYFP20].append(native(rec.shape))
    return {geoid: union_all(pieces, grid_size=OVERLAY_GRID) for geoid, pieces in parts.items()}


def projected_parts(archive, mask, roster):
    with shapefile.Reader(str(archive)) as reader:
        districts = {int(row.record.DISTRICT_I): native(row.shape) for row in reader.iterShapeRecords()}
    require(set(districts) == set(range(1, 7)), "Expected six official congressional district polygons")
    output = {}
    for geoid, members in sorted(roster.items()):
        parish = mask[geoid]
        for n in sorted(members):
            g = parish if len(members) == 1 else polygons(intersection(parish, districts[n], grid_size=OVERLAY_GRID))
            require(not g.is_empty and g.area > 0, f"Missing geometry in {geoid} district {n}")
            output[geoid, n] = transform(TO_METRES, g)
        whole = transform(TO_METRES, parish).area
        summed = sum(output[geoid, n].area for n in members)
        require(abs(whole - summed) < max(1000, whole * 0.0001), f"Partial parish coverage: {geoid}")
    return output


def write_layer(year, parts, previous, identities, report, portions):
    keys = list(parts)
    simplified = coverage_simplify(list(parts.values()), DISPLAY_TOLERANCE_M)
    features = []
    display_shapes = []
    excluded = {row["parish_code"] for row in report["no_election"]}
    for (geoid, district), simple in zip(keys, simplified, strict=True):
        wgs = orient_polygons(normalize(polygons(set_precision(transform(TO_WGS, simple), 0.00001))))
        require(not wgs.is_empty and wgs.is_valid, f"Unusable display feature {year}/{geoid}/{district}")
        largest = max(wgs.geoms, key=lambda part: part.area) if wgs.geom_type == "MultiPolygon" else wgs
        point = largest.representative_point()
        props = {**identities[geoid], "district": district, "label_pt": [round(point.x, 5), round(point.y, 5)]}
        require(wgs.covers(Point(props["label_pt"])), f"Label falls outside {year}/{geoid}/{district}")
        display_shapes.append(wgs)
        if year == "2026":
            code = props["parish_code"]
            counts = portions["parishes"].get(code, {}).get(str(district))
            status = "reported" if counts is not None else "no_election" if code in excluded else "no_published_rows"
            props.update({"participation_status": status, "election_date": portions["election_date"],
                          "reporting_period_end": portions["reporting_period_end"], "report_date": portions["report_printed_at"][:10]})
            props.update(counts if counts is not None else dict.fromkeys(report["statewide"]))
        if previous:
            prior = {n: g for (fips, n), g in previous.items() if fips == geoid}
            minimum = max(100000, sum(g.area for g in prior.values()) * 0.001)
            current = parts[geoid, district]
            props["received_from"] = [n for n, old in prior.items() if n != district and old.intersection(current).area > minimum]
        features.append({"type": "Feature", "properties": props, "geometry": mapping(wgs)})
    require(coverage_is_valid(display_shapes), f"Display fragments overlap or disagree on shared edges: {year}")
    payload = {"type": "FeatureCollection", "name": f"Louisiana {year} Act 2 by parish and congressional district",
               "source_manifest": "data/sources/congressional_plans/source_manifest.json", "features": features}
    (OUT / f"parish_districts_{year}.geojson").write_text(json.dumps(payload, separators=(",", ":")) + "\n")


def build(cache):
    cache.mkdir(parents=True, exist_ok=True)
    source = json.loads(MANIFEST.read_text())
    report = json.loads((OUT / "early_voting_2026-12-12.json").read_text())
    portions = json.loads((OUT / "early_voting_parish_districts_2026-12-12.json").read_text())
    identities = {r["geoid"]: {k: r[k] for k in ("geoid", "parish_code", "parish")} for r in report["parishes"] + report["no_election"]}
    lookup = {parish_key(p["parish"]): geoid for geoid, p in identities.items()}
    mask = parish_shapes(source["parish_mask"])
    require(len(mask) == 64 and set(mask) == set(identities), "Parish crosswalk mismatch")
    previous = {}
    for year, plan in sorted(source["plans"].items()):
        pdf = load_source(cache, f"{year}-roster.pdf", plan["parish_roster"])
        archive = load_source(cache, f"{year}-district.zip", plan["district_shapes"])
        roster = read_roster(pdf, lookup)
        if year == "2026":
            coverage = json.loads((OUT / "runoff_coverage_2026-12-12.json").read_text())["parishes"]
            for geoid, members in roster.items():
                require(members == set(coverage[identities[geoid]["parish_code"]]["congressional_districts"]),
                        f"November ballot roster and adopted 2026 plan differ for {geoid}")
        parts = projected_parts(archive, mask, roster)
        if year == "2026":
            for code, values in portions["parishes"].items():
                geoid = next(g for g, r in identities.items() if r["parish_code"] == code)
                require({int(n) for n in values} <= roster[geoid], f"Unmapped CG value in parish {code}")
        write_layer(year, parts, previous, identities, report, portions)
        previous = parts
        print(f"{year}: verified 64 parish rosters, six district subtotals and {len(parts)} mapped portions.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, help="Directory for verified downloads")
    options = parser.parse_args()
    if options.cache_dir:
        build(options.cache_dir)
    else:
        with TemporaryDirectory() as tmp:
            build(Path(tmp))
