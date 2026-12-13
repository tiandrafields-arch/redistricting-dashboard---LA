"""Exercise the December parish selection, official coverage and public share controls."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import struct
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from runoff_browser import check_demographic_tables, open_november_archive, open_legacy


ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((ROOT / "data/processed/early_voting_2026-12-12.json").read_text())
EAST_BATON_ROUGE = next(row for row in REPORT["parishes"] if row["parish_code"] == "17")
PARISH_SELECTORS = ("#civic-parish-select", "#parish-select", "#vp-parish", "#vp-org-parish")


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def expect_selection(page, code):
    for selector in PARISH_SELECTORS:
        expect(page.locator(selector)).to_have_value(code)
    assert parse_qs(urlsplit(page.url).query)["parish"] == [code]


def check_east_baton_rouge(page):
    profile = page.locator("#dec-profile-content")
    expect(profile.get_by_role("heading", name="East Baton Rouge Parish")).to_be_visible()
    expect(profile.locator(".dp-number")).to_have_text("28,635")
    check_demographic_tables(profile, EAST_BATON_ROUGE)
    expect(profile).to_contain_text("23,866")
    expect(profile).to_contain_text("4,769")
    assert profile.locator(".dp-map path").get_attribute("d").startswith("M")
    expect(profile).to_contain_text("Provisional Consulting LLC")
    expect(profile).to_contain_text("Louisiana Secretary of State")
    expect(profile).to_contain_text("Tia Fields")
    ballot = page.locator("#dec-profile-ballot")
    house_links = ballot.locator('a[href^="#house-district-"]')
    expect(house_links).to_have_count(1)
    expect(house_links).to_have_attribute("href", "#house-district-6")
    expect(ballot).to_contain_text(re.compile(r"districts\s+2 and 6", re.I))
    expect(ballot.get_by_role("link", name=re.compile("sample ballot", re.I))).to_be_visible()


def check_exports(page):
    profile = page.locator("#dec-profile-content")
    profile.get_by_role("button", name="Copy parish link").click()
    expect(profile).to_contain_text("Parish link copied")
    copied = page.evaluate("navigator.clipboard.readText()")
    url = urlsplit(copied)
    assert parse_qs(url.query) == {"parish": ["17"]}
    assert url.fragment == "dec-parish-17"

    # Verify that the downloaded graphic draws the parish figures as well as its header.
    page.evaluate("""() => {
        const draw = CanvasRenderingContext2D.prototype.fillText;
        window.profileDrawing = [];
        CanvasRenderingContext2D.prototype.fillText = function (text, ...args) {
            window.profileDrawing.push(String(text));
            return draw.call(this, text, ...args);
        };
    }""")
    with page.expect_download() as event:
        profile.get_by_role("button", name=re.compile("Download image")).click()
    download = event.value
    assert "East_Baton_Rouge" in download.suggested_filename and download.suggested_filename.endswith(".png")
    data = download.path().read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (1200, 840)
    drawn = "\n".join(page.evaluate("window.profileDrawing"))
    for field in ("democratic", "black", "female", "sex_unallocated"):
        count = EAST_BATON_ROUGE[field]
        assert f"{count:,}" in drawn and f"{100 * count / EAST_BATON_ROUGE['total']:.2f}%" in drawn

    page.evaluate("window.print = () => { window.profilePrintRequested = true; }")
    profile.get_by_role("button", name="Print profile").click()
    assert page.evaluate("window.profilePrintRequested")
    page.emulate_media(media="print")
    printed = page.locator("#dec-profile-printout")
    expect(printed).to_be_visible()
    check_demographic_tables(printed, EAST_BATON_ROUGE)
    expect(printed).to_contain_text("East Baton Rouge Parish")
    expect(printed).to_contain_text("December 6, 2026")
    expect(printed).to_contain_text("Provisional Consulting LLC")
    expect(page.locator("main")).to_be_hidden()
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    page.emulate_media(media="screen")
    expect(printed).to_have_count(0)
    return copied


def exercise_browser(browser, base):
    context = browser.new_context(viewport={"width": 320, "height": 800}, accept_downloads=True)
    try:
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))
        page = context.new_page()
        page.goto(base)
        open_legacy(page)
        page.locator("#civic-parish-select").select_option("17")
        expect_selection(page, "17")
        check_east_baton_rouge(page)
        shared = check_exports(page)

        open_november_archive(page)
        page.locator("#parish-select").select_option("36")
        expect_selection(page, "36")
        expect(page.locator(".dp-no-election")).to_have_text("No December election")
        expect(page.locator("#dec-profile-content .dp-number")).to_have_count(0)
        expect(page.locator("#dec-profile-content .dec-demographic-tables")).to_have_count(0)
        expect(page.locator("#dec-profile-ballot")).to_contain_text("no December 12 election")

        page.locator("#vp-tab-org").click()
        page.locator("#vp-org-parish").select_option("09")
        expect_selection(page, "09")
        ballot = page.locator("#dec-profile-ballot")
        expect(ballot).to_contain_text("no U.S. House runoff")
        expect(ballot.locator('a[href^="#house-district-"]')).to_have_count(0)

        page.locator("#vp-tab-voter").click()
        page.locator("#vp-parish").select_option("63")
        expect_selection(page, "63")
        expect(ballot.locator('a[href^="#house-district-"]')).to_have_attribute("href", "#house-district-5")

        shape = page.locator('#map-shapes path[data-code="17"]')
        shape.focus()
        page.keyboard.press("Enter")
        expect_selection(page, "17")
        check_east_baton_rouge(page)

        restored = context.new_page()
        restored.goto(base + "#parish-map")
        expect(restored.locator("#december-parish-map")).to_be_in_viewport()
        assert urlsplit(restored.url).fragment == "december-parish-map"
        assert restored.locator("#november-archive").get_attribute("open") is None

        restored.goto(base + "?parish=17&view=race&group=black&measure=share#parish-map")
        expect(restored.locator("#november-parish-map")).to_be_in_viewport()
        expect(restored.locator("#parish-select")).to_have_value("17")
        expect(restored.locator("#map-metric")).to_have_value("share")
        assert urlsplit(restored.url).fragment == "november-parish-map"

        restored.goto(shared)
        expect_selection(restored, "17")
        check_east_baton_rouge(restored)
        expect(restored.locator("#december-parish-profile")).to_be_in_viewport()
        assert restored.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    finally:
        context.close()

    plain = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 800})
    try:
        plain.goto(shared)
        target = plain.locator("#dec-parish-17")
        expect(target).to_be_in_viewport()
        expect(target).to_contain_text("East Baton Rouge")
        expect(target).to_contain_text("28,635")
        check_demographic_tables(target, EAST_BATON_ROUGE)
    finally:
        plain.close()


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticFiles, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"))
            try:
                exercise_browser(browser, f"http://127.0.0.1:{server.server_port}/")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("December parish selection, race coverage, PNG, print and shared link checks passed.")


if __name__ == "__main__":
    main()
