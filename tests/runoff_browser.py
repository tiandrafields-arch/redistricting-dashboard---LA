"""Exercise the public December report with and without JavaScript."""
import json
from pathlib import Path

from playwright.sync_api import expect


def open_november_archive(page):
    archive = page.locator("details#november-archive")
    if archive.get_attribute("open") is None:
        archive.locator(":scope > summary").click()
    expect(archive.locator("#parish-map")).to_be_visible()


def check_december_map(page, data, scripts):
    section = page.locator("#december-parish-map")
    expect(section).to_be_visible()
    shapes = section.locator("#dm-shapes a[data-code]")
    expect(shapes).to_have_count(64)
    expect(section.locator("path.dm-none")).to_have_count(4)
    displayed = {
        row["code"]: row for row in shapes.evaluate_all("(items) => items.map(a => ({...a.dataset}))")
    }
    for row in data["parishes"]:
        mapped = displayed[row["parish_code"]]
        assert tuple(int(mapped[key]) for key in ("total", "inPerson", "absentee")) == (
            row["total"], row["in_person"], row["absentee"]
        )
    for row in data["no_election"]:
        assert "total" not in displayed[row["parish_code"]]
    expect(section.locator("#dm-detail")).to_contain_text("28,635")
    expect(section.locator("#dm-legend")).to_contain_text("No December election")
    parish = section.locator('#dm-shapes a[data-code="17"]')
    if scripts:
        for metric, expected_value in (("in_person", "23,866"), ("absentee", "4,769"), ("total", "28,635")):
            section.locator("#dm-measure").select_option(metric)
            assert expected_value in parish.get_attribute("aria-label")
            expect(section.locator("#dm-detail")).to_contain_text(expected_value)
        parish.focus()
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowLeft")
        expect(parish).to_be_focused()
        page.keyboard.press("Enter")
        expect(parish).to_have_attribute("aria-current", "true")
        expect(page.locator("#civic-parish-select")).to_have_value("17")
        for value in ("28,635", "23,866", "4,769"):
            expect(section.locator("#dm-detail")).to_contain_text(value)
        section.locator('#dm-shapes a[data-code="36"]').focus()
        page.keyboard.press("Space")
        expect(section.locator("#dm-detail")).to_contain_text("No December election")
        expect(page.locator("#civic-parish-select")).to_have_value("36")
        page.locator("#civic-parish-select").select_option("")
        expect(section.locator("#dm-detail")).to_contain_text("Highest ballot counts")
    else:
        expect(section.locator("#dm-controls")).to_be_hidden()
        parish.focus()
        page.keyboard.press("Enter")
        page.wait_for_url("**/?parish=17#dec-parish-17")
        target = page.locator("#dec-parish-17")
        expect(target).to_be_in_viewport()
        expect(target).to_contain_text("28,635")


def check_december_landing(page, data, scripts):
    archive = page.locator("details#november-archive")
    assert archive.get_attribute("open") is None
    expect(archive.locator("#selected-total")).to_be_hidden()
    for section in ("#december-early", "#december-parish-map", "#december-parish-profile", "#runoff-candidates"):
        expect(page.locator(section)).to_be_visible()
    report = page.locator("#december-early")
    for value in ("179,353", "145,244", "34,109"):
        expect(report.locator(".dec-summary")).to_contain_text(value)
    expect(report).to_contain_text("December 6, 2026")
    expect(report).to_contain_text("December 7")
    white = "rgb(255, 255, 255)"
    for surface in ("body", "#december-early", "#december-parish-map"):
        background = page.locator(surface).evaluate("""element => {
            for (let node = element; node; node = node.parentElement) {
                const color = getComputedStyle(node).backgroundColor;
                if (color !== 'rgba(0, 0, 0, 0)' && color !== 'transparent') return color;
            }
            return '';
        }""")
        assert background == white, (surface, background)
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")
    check_december_map(page, data, scripts)


def check_december_page(browser, base):
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "data/processed/early_voting_2026-12-12.json").read_text())
    for scripts in (False, True):
        page = browser.new_page(java_script_enabled=scripts, viewport={"width": 320, "height": 800})
        try:
            page.goto(base, wait_until="networkidle")
            check_december_landing(page, data, scripts)
            # Reset the parish link used to verify the static fallback.
            if not scripts:
                page.goto(base, wait_until="networkidle")
            candidate_link = page.locator('a[href="#runoff-candidates"]').first
            candidate_link.focus()
            page.keyboard.press("Enter")
            page.wait_for_function("location.hash === '#runoff-candidates'")
            candidates = page.locator("#runoff-candidates")
            expect(candidates).to_be_in_viewport()
            expected_candidates = {
                5: [("Gabe Firment", "Republican", 63), ("Patricia Pat Moore", "Democrat", 66)],
                6: [("Chauna Banks", "Democrat", 60), ("Blake Miguez", "Republican", 67)],
            }
            portrait_sizes = set()
            for district, ballot in expected_candidates.items():
                people = candidates.locator(f"#house-district-{district} .runoff-person")
                assert people.count() == len(ballot)
                for person, (name, party, number) in zip(people.all(), ballot):
                    label = " ".join(person.inner_text().translate(str.maketrans("", "", '"“”')).split())
                    assert name in label
                    assert party in label.split()
                    assert f"Ballot {number}" in label
                    portrait = person.locator("img.runoff-portrait")
                    assert portrait.get_attribute("alt") == ""
                    assert name.split()[-1].lower() in portrait.get_attribute("src").lower()
                    portrait.evaluate("image => image.decode()")
                    rendered = portrait.evaluate("""image => {
                        const bounds = image.getBoundingClientRect();
                        const style = getComputedStyle(image);
                        return [bounds.width, bounds.height, style.borderRadius, image.naturalWidth];
                    }""")
                    width, height, radius, source_width = rendered
                    assert width == height and width > 0 and source_width >= width
                    assert radius == "50%" or (radius.endswith("px") and float(radius[:-2]) >= width / 2)
                    portrait_sizes.add(width)
            assert len(portrait_sizes) == 1
            section = page.locator("#december-early")
            assert section.is_visible()
            assert "179,353" in section.locator(".dec-summary").inner_text()
            assert [r.inner_text().split() for r in section.locator(".dec-districts tbody tr").all()] == [
                ["5", "43,881", "9,466", "53,347"], ["6", "41,548", "7,825", "49,373"]
            ]
            section.locator("#dec-parishes > summary").focus()
            page.keyboard.press("Enter")
            rows = section.locator("#dec-parish-list > li")
            assert rows.count() == 64
            actual = {r["code"]: r["total"] for r in rows.evaluate_all("(rows) => rows.map(r => ({...r.dataset}))")}
            expected = {r["parish_code"]: str(r["total"]) for r in data["parishes"]}
            expected.update({r["parish_code"]: "" for r in data["no_election"]})
            assert actual == expected
            if scripts:
                page.locator("#dec-query").fill("East Baton Rouge")
                assert section.locator("#dec-parish-list > li:visible").count() == 1
            parish = section.locator('#dec-parish-list > li[data-code="17"]')
            parish.locator("summary").focus()
            page.keyboard.press("Space")
            assert "23,866" in parish.inner_text() and "4,769" in parish.inner_text()
            if scripts:
                page.locator("#dec-query").fill("Orleans")
                assert "No election" in section.locator("#dec-parish-list > li:visible").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        finally:
            page.close()
