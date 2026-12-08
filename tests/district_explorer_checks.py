"""Browser checks for district boundaries and the dated December participation layer."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect

PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"


def check_gis_downloads(statewide):
    folder = PROCESSED.parents[1] / "assets" / "gis"
    layout = json.loads((folder / "civic-lens.webmap.json").read_text())
    layers = {layer["id"]: layer for layer in layout["operationalLayers"]}
    assert set(layers) == {"participation", "districts2024", "districts2026"}
    assert not layers["districts2024"]["visibility"] and layers["districts2026"]["visibility"]
    with ZipFile(folder / "civic-lens-louisiana.gpkg.zip") as archive, closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(archive.read("civic-lens-louisiana.gpkg"))
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        for name, layer in layers.items():
            assert layer["layerType"] == "GeoJSON"
            file = PROCESSED / layer["url"].rsplit("/", 1)[1]
            features = json.loads(file.read_text())["features"]
            assert db.execute("SELECT srs_id FROM gpkg_geometry_columns WHERE table_name=?", (name,)).fetchone() == (4326,)
            assert db.execute(f"SELECT count(geom) FROM {name}").fetchone() == (len(features),)
        assert db.execute("SELECT count(*), sum(total) FROM participation").fetchone() == (64, statewide)
        assert db.execute("SELECT sum(total) FROM districts2026").fetchone() == (statewide,)
        assert "total" not in {r[1] for r in db.execute("PRAGMA table_info(districts2024)")}


def check_explorer(page, data, scripts):
    section = page.locator("#district-boundaries")
    section.locator("#dx-title").scroll_into_view_if_needed()
    if scripts:
        expect(section.locator("#dx-controls")).to_be_visible(timeout=10000)
    table = section.locator("#dx-table")
    table.locator("summary").focus()
    page.keyboard.press("Enter")
    expect(table.locator("table")).to_be_visible()
    rows = table.locator("tbody tr").evaluate_all("""rows => rows.map(row => ({
        code: row.dataset.code, total: row.dataset.total, text: row.cells[3].textContent,
        plans: [row.cells[1].textContent, row.cells[2].textContent],
        missing: Array.from(row.cells[4].querySelectorAll('span:not([data-total])'), p => p.textContent),
        parts: Object.fromEntries(Array.from(row.querySelectorAll('[data-district][data-total]'), p =>
            [p.dataset.district, [+p.dataset.total, +p.dataset.inPerson, +p.dataset.absentee]]))
    }))""")
    expected = {r["parish_code"]: r for r in data["parishes"] + data["no_election"]}
    assert len(rows) == len(expected) == 64 and {r["code"] for r in rows} == set(expected)
    portions = json.loads((PROCESSED / "early_voting_parish_districts_2026-12-12.json").read_text())["parishes"]
    memberships = {}
    for year in (2024, 2026):
        memberships[year] = {}
        for feature in json.loads((PROCESSED / f"parish_districts_{year}.geojson").read_text())["features"]:
            prop = feature["properties"]
            memberships[year].setdefault(prop["parish_code"], []).append(prop["district"])
    for row in rows:
        code = row["code"]
        for index, year in enumerate((2024, 2026)):
            numbers = [int(n.strip()) for n in row["plans"][index].split(",")]
            assert numbers == sorted(memberships[year][code])
        if "total" not in expected[code]:
            assert row["total"] == "" and row["text"] == "No December election" and not row["parts"] and not row["missing"]
            continue
        total = expected[code]["total"]
        assert row["text"] == f"{total:,}" and int(row["total"]) == total
        fields = ("total", "in_person", "absentee")
        assert row["parts"] == {n: [r[f] for f in fields] for n, r in portions[code].items()}
        assert sum(r[0] for r in row["parts"].values()) == total
        missing = sorted(set(memberships[2026][code]) - {int(n) for n in portions[code]})
        assert row["missing"] == [f"District {n} · No separate count published" for n in missing]
    for n in (5, 6):
        expect(section.locator(f'.dx-links a[href="assets/briefs/congressional-district-{n}.pdf"]')).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    expect(table.locator(".dx-scroll")).to_be_visible()
    table.locator("summary").click()
    if not scripts:
        check_gis_downloads(data["statewide"]["total"])
        expect(section.locator("#dx-controls")).to_be_hidden()
        return

    picker = section.locator("#dx-parish")
    picker.select_option("17")
    expect(section.locator("#dx-parish-title")).to_have_text("East Baton Rouge Parish")
    expect(section.locator("#dx-change")).to_contain_text("District")
    panel = section.locator("#dx-selection")
    use_district = section.locator("#dx-picks").get_by_role("button")
    for number in (2, 6):
        pick = use_district.filter(has_text=f"District {number}")
        pick.focus()
        page.keyboard.press("Enter")
        expect(pick).to_have_attribute("aria-pressed", "true")
        record = portions["17"][str(number)]
        expect(panel.locator(".dx-numbers dd")).to_have_text(
            [f"{record[f]:,}" for f in ("total", "in_person", "absentee")]
        )
        expect(panel).to_contain_text("28,635")
        expect(panel.locator(".dx-roster img")).to_have_count(2 if number == 6 else 0)
    expect(panel).to_contain_text("Chauna Banks")
    expect(panel).to_contain_text("Blake Miguez")

    # Zoom by one step and compare the rendered map after a roundtrip through 2024.
    # This catches silently restoring the fit-to-parish zoom on plan changes.
    shapes = section.locator("#dx-map path.leaflet-interactive")
    expect(shapes).to_have_count(2)
    first_path = shapes.first.get_attribute("d")
    section.locator(".leaflet-control-zoom-in").click()
    expect(shapes.first).not_to_have_attribute("d", first_path)
    expect(section.locator("#dx-map")).not_to_have_class(re.compile(r"leaflet-zoom-anim"))
    zoomed_paths = sorted(shapes.evaluate_all("paths => paths.map(p => p.getAttribute('d'))"))
    old_plan = section.locator('input[name="dx-year"][value="2024"]')
    old_plan.check()
    expect(panel).to_contain_text("2024")
    expect(panel.locator(".dx-numbers, .dx-roster")).to_have_count(0)
    expect(panel).not_to_contain_text("24,348")
    section.locator('input[name="dx-year"][value="2026"]').check()
    expect(shapes).to_have_count(2)
    assert sorted(shapes.evaluate_all("paths => paths.map(p => p.getAttribute('d'))")) == zoomed_paths

    picker.select_option("36")
    expect(panel).to_contain_text("no December 12 election")
    expect(panel.locator(".dx-numbers, .dx-roster")).to_have_count(0)
    picker.select_option("17")
    panel_box = section.locator(".dx-panel")
    plot = section.locator(".dx-plot")
    prior = page.viewport_size
    try:
        for w in (320, 1280):
            page.set_viewport_size({"width": w, "height": 900})
            box, figure = panel_box.bounding_box(), plot.bounding_box()
            assert (box["y"] >= figure["y"] + figure["height"] - 1 if w == 320 else box["x"] >= figure["x"] + figure["width"] - 1)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    finally:
        page.set_viewport_size(prior)
        page.locator("#civic-parish-select").select_option("")
