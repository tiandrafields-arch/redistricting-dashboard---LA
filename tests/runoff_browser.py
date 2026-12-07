"""Exercise the public December report with and without JavaScript."""
import json
from pathlib import Path

from playwright.sync_api import expect


def check_december_page(browser, base):
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "data/processed/early_voting_2026-12-12.json").read_text())
    for scripts in (False, True):
        page = browser.new_page(java_script_enabled=scripts, viewport={"width": 320, "height": 800})
        try:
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
            parish = section.locator('[data-code="17"]')
            parish.locator("summary").focus()
            page.keyboard.press("Space")
            assert "23,866" in parish.inner_text() and "4,769" in parish.inner_text()
            if scripts:
                page.locator("#dec-query").fill("Orleans")
                assert "No election" in section.locator("#dec-parish-list > li:visible").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        finally:
            page.close()
