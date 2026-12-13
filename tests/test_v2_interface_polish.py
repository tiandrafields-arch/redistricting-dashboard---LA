"""Public interface acceptance checks against the unchanged published source files."""

import csv
import json
import re
import threading
import time
import unittest
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
OUTPUT = ROOT / "test-output/interface-polish"
WIDTHS = (320, 390, 768, 1440)
LEGACY = "?view=overview&group=all&measure=rate&parish=15#runoffs"
INITIAL_SOURCES = (
    "parish_participation_2026-11-03_revised.json",
    "v2_parish_neighbors.json",
    "v2_registration_parish_district_2026.csv",
    "v2_december_turnout_20261212.json",
)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class SlowDataHandler(QuietHandler):
    """Keep real data responses pending while the initial document renders."""

    def do_GET(self):
        if any(urlsplit(self.path).path.endswith(name) for name in INITIAL_SOURCES):
            time.sleep(1.5)
        super().do_GET()


class InitialDataParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = False
        self.fragments = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("id") == "resident-initial-data":
            self.capture = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.fragments.append(data)


def start_server(handler=QuietHandler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/"


def capture_errors(page):
    errors = {"exceptions": [], "console": [], "http": []}
    page.on("pageerror", lambda error: errors["exceptions"].append(str(error)))
    page.on("console", lambda message: errors["console"].append({"text": message.text, "location": message.location}) if message.type == "error" else None)
    page.on("response", lambda response: errors["http"].append({"url": response.url, "status": response.status}) if response.status >= 400 else None)
    return errors


class InterfacePolish(unittest.TestCase):
    def assert_clean(self, errors, context):
        self.assertFalse(any(errors.values()), (context, errors))

    def assert_no_overflow(self, page, context):
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"), context)

    def assert_heading_clear(self, page, selector):
        page.locator(selector).evaluate("node => node.scrollIntoView({block:'start', behavior:'instant'})")
        bounds = page.evaluate("""selector => {
            const header = document.querySelector('#resident-navigation').getBoundingClientRect();
            const title = document.querySelector(selector).getBoundingClientRect();
            return {headerBottom: header.bottom, titleTop: title.top, titleBottom: title.bottom, height: innerHeight};
        }""", selector)
        self.assertGreaterEqual(bounds["titleTop"], bounds["headerBottom"] - 1, bounds)
        self.assertLess(bounds["titleTop"], bounds["height"], bounds)

    def assert_sticky(self, page, section, width):
        self.assert_heading_clear(page, f"#v2-{section}-title")
        for distance in (250, 650):
            page.evaluate("distance => window.scrollBy({top:distance, behavior:'instant'})", distance)
            box = page.locator("#resident-navigation").bounding_box()
            self.assertIsNotNone(box)
            self.assertLessEqual(abs(box["y"]), 1, (width, section, box))
            self.assertGreater(box["height"], 0)
            self.assertLessEqual(box["x"] + box["width"], width + 1)
            expect(page.locator("#resident-parish")).to_be_in_viewport()
            expect(page.locator("#resident-election")).to_be_in_viewport()
            self.assert_no_overflow(page, (width, section, distance))

    def test_initial_snapshot_matches_sources(self):
        parser = InitialDataParser()
        parser.feed((ROOT / "index.html").read_text())
        self.assertTrue(parser.fragments, "Initial data must be present in the document")
        seed = json.loads("".join(parser.fragments))
        self.assertEqual(seed["baseline"], json.loads((DATA / INITIAL_SOURCES[0]).read_text()))
        self.assertEqual(seed["neighbors"], json.loads((DATA / INITIAL_SOURCES[1]).read_text()))
        self.assertEqual(seed["december"], json.loads((DATA / INITIAL_SOURCES[3]).read_text()))
        with (DATA / INITIAL_SOURCES[2]).open(newline="") as stream:
            records = [
                {key: value if index < 3 else int(value) for index, (key, value) in enumerate(row.items())}
                for row in csv.DictReader(stream) if row["date"] == "2026-11-01"
            ]
        self.assertEqual(seed["registration"], records)
        self.assertEqual(len(records), 79)
        self.assertEqual(sum(row["total"] for row in records), 2984520)

    def test_controls_layout_and_routing(self):
        server, base = start_server()
        OUTPUT.mkdir(parents=True, exist_ok=True)
        report = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                for width in WIDTHS:
                    page = browser.new_page(viewport={"width": width, "height": 900}, accept_downloads=True)
                    errors = capture_errors(page)
                    page.goto(base, wait_until="networkidle")
                    expect(page.locator("html")).to_have_attribute("data-v2-data", "ready")
                    expect(page.locator("[data-resident-parish]")).to_have_count(1)
                    expect(page.locator("[data-resident-election]")).to_have_count(1)
                    expect(page.locator("#resident-navigation #resident-parish")).to_be_visible()
                    expect(page.locator("#resident-navigation #resident-election")).to_be_visible()
                    self.assertFalse(page.locator("#v2-app").get_by_text("Resident experience review", exact=True).count())
                    self.assertEqual(page.locator("#comparison-parish,#comparison-election,#v2-equity-geo,#explorer-election,select#v2-goal-parish,select#v2-precinct-parish").count(), 0)
                    layout = page.evaluate("""() => {
                        const nav = document.querySelector('.v2-nav').getBoundingClientRect();
                        const parish = document.querySelector('#resident-parish').getBoundingClientRect();
                        return {navBottom:nav.bottom, controlTop:parish.top};
                    }""")
                    self.assertGreaterEqual(layout["controlTop"], layout["navBottom"] - 1, layout)
                    expect(page.locator("#resident-comparison-label")).to_have_text("Participation gap")
                    expect(page.locator("#resident-comparison")).to_have_text("1,485,474")
                    expect(page.locator("#resident-comparison-note")).to_have_text("49.75% of registered voters did not vote")
                    expect(page.locator("#resident-rate")).to_have_text("50.25%")
                    self.assert_no_overflow(page, (width, "overview"))
                    notes = page.locator("#resident-kpis article > details.source-audit")
                    expect(notes).to_have_count(3)
                    for index in range(3):
                        expect(page.locator("#resident-kpis article").nth(index).locator(":scope > p")).to_have_count(1)
                        note = notes.nth(index)
                        expect(note).not_to_have_attribute("open", "")
                        expect(note.locator("summary")).to_have_text("Source and audit notes")
                        note.locator("summary").click()
                        expect(note).to_have_attribute("open", "")
                        self.assertGreater(len(note.inner_text().strip()), len("Source and audit notes") + 10)
                        note.locator("summary").click()
                    page.screenshot(path=OUTPUT / f"overview-{width}.png", full_page=True)

                    page.locator("#resident-parish").select_option("15")
                    expect(page.locator("#resident-comparison-label")).to_have_text("Statewide comparison")
                    expect(page.locator("#resident-comparison")).to_have_text("1.21 pp")
                    expect(page.locator("#resident-comparison-note")).to_contain_text("Below")
                    expect(page.locator("#resident-rate")).to_have_text("49.04%")
                    self.assertEqual(parse_qs(urlsplit(page.url).query)["parish"], ["15"])
                    page.locator('[data-v2-route="parish"]').click()
                    expect(page.locator("#parish-compare-content tbody tr")).to_have_count(7)
                    expect(page.locator("#parish-compare-content")).to_contain_text("Concordia Parish")
                    expect(page.locator("#parish-compare-content")).to_contain_text("Avoyelles Parish")
                    self.assert_sticky(page, "parish", width)
                    page.screenshot(path=OUTPUT / f"comparison-{width}.png", full_page=True)

                    # Changing one control updates every resident section, including hidden sections.
                    page.locator("#resident-parish").select_option("17")
                    expect(page.locator("#resident-takeaway")).to_contain_text("East Baton Rouge Parish")
                    expect(page.locator("#parish-compare-content tbody tr").first).to_contain_text("East Baton Rouge Parish")
                    expect(page.locator("#explorer-result")).to_contain_text("East Baton Rouge Parish")
                    self.assertEqual(parse_qs(urlsplit(page.url).query)["parish"], ["17"])
                    page.locator("#resident-parish").select_option("15")
                    page.locator('[data-v2-route="overview"]').click()
                    page.locator("#resident-election").select_option("20261212")
                    expect(page.locator("#resident-takeaway")).to_contain_text("December 12")
                    expect(page.locator("#resident-rate")).to_have_text("Pending")
                    page.locator("#v2-overview .resident-bridge a").click()
                    expect(page.locator("#v2-explorer")).to_be_visible()
                    expect(page.locator("#resident-parish")).to_have_value("15")
                    expect(page.locator("#resident-election")).to_have_value("20261212")
                    query = parse_qs(urlsplit(page.url).query)
                    self.assertEqual((query["parish"], query["election"]), (["15"], ["20261212"]))
                    expect(page.locator("#explorer-export")).to_be_disabled()
                    page.locator("#resident-election").select_option("20261103")
                    expect(page.locator("#explorer-result tbody tr")).to_have_count(1)
                    expect(page.locator("#explorer-export")).to_be_enabled()
                    self.assert_sticky(page, "explorer", width)
                    if page.locator("#v2-election-research").get_attribute("open") is None:
                        page.locator("#v2-election-research > summary").click()
                    methods_note = page.locator("#v2-election-analysis details.source-audit").filter(has_text="Separate cumulative SOS report through November 9")
                    expect(methods_note).to_have_count(1)
                    expect(methods_note).not_to_have_attribute("open", "")
                    expect(methods_note.locator("p")).to_be_hidden()
                    methods_note.locator("summary").click()
                    expect(methods_note.locator("p")).to_be_visible()
                    methods_note.locator("summary").click()
                    expect(page.locator("#v2-race-selector [data-race-select]")).to_have_count(7)
                    expect(page.locator(".v2-race-panel:visible")).to_have_count(1)
                    expect(page.locator('[data-race="senate"]')).to_be_visible()
                    for race in ("senate", *(f"house-{number}" for number in range(1, 7))):
                        tab = page.locator(f'[data-race-select="{race}"]')
                        tab.click()
                        expect(tab).to_have_attribute("aria-selected", "true")
                        expect(page.locator(".v2-race-panel:visible")).to_have_count(1)
                        expect(page.locator(f'[data-race="{race}"]')).to_be_visible()
                        expect(page.locator(f'[data-race="{race}"] table')).to_have_count(1)
                        expect(page.locator(f'[data-race="{race}"] details.source-audit')).not_to_have_attribute("open", "")
                        expect(page.locator(f'[data-race="{race}"] details.source-audit')).to_contain_text("certification not established")
                        self.assert_no_overflow(page, (width, race))
                    active = page.locator('[data-race-select="house-6"]')
                    active.press("Home")
                    expect(page.locator('[data-race-select="senate"]')).to_be_focused()
                    expect(page.locator('[data-race="senate"]')).to_be_visible()
                    page.keyboard.press("ArrowRight")
                    expect(page.locator('[data-race-select="house-1"]')).to_be_focused()
                    expect(page.locator('[data-race="house-1"]')).to_be_visible()
                    page.keyboard.press("End")
                    expect(page.locator('[data-race-select="house-6"]')).to_be_focused()
                    page.keyboard.press("ArrowRight")
                    expect(page.locator('[data-race-select="senate"]')).to_be_focused()
                    page.screenshot(path=OUTPUT / f"explorer-{width}.png", full_page=True)

                    # The preserved archive keeps its own historical controls and exact links.
                    page.goto(base + LEGACY, wait_until="networkidle")
                    expect(page.locator("#v2-legacy")).to_have_attribute("open", "")
                    expect(page.locator("#selection-title")).to_contain_text("Concordia Parish")
                    expect(page.locator("#civic-parish-select")).to_have_value("15")
                    expect(page.locator("#parish-select")).to_have_value("15")
                    expect(page.locator("#map-metric")).to_have_value("rate")
                    self.assertEqual(parse_qs(urlsplit(page.url).query), {"view": ["overview"], "group": ["all"], "measure": ["rate"], "parish": ["15"]})
                    self.assertEqual(urlsplit(page.url).fragment, "runoffs")
                    expect(page.locator("#runoff-title")).to_be_in_viewport()
                    self.assert_heading_clear(page, "#runoff-title")
                    self.assert_no_overflow(page, (width, "legacy"))
                    page.screenshot(path=OUTPUT / f"legacy-{width}.png")
                    original = page.url
                    page.locator('[data-v2-route="explorer"]').click()
                    self.assertEqual(parse_qs(urlsplit(page.url).query)["view"], ["overview"])
                    page.go_back(wait_until="domcontentloaded")
                    self.assertEqual(page.url, original)
                    expect(page.locator("#v2-legacy")).to_have_attribute("open", "")
                    page.go_forward(wait_until="domcontentloaded")
                    expect(page.locator("#v2-explorer")).to_be_visible()
                    expect(page.locator("#resident-parish")).to_have_value("15")
                    self.assert_clean(errors, width)
                    report.append({"width": width, "status": "passed", "console_errors": 0, "javascript_exceptions": 0, "http_errors": 0, "checks": ["single controls", "sticky scrolling", "gap and comparison", "shared state", "context bridge", "seven races", "keyboard", "source disclosures", "legacy anchor", "history"]})
                    print(f"PASS {width}px: sticky controls, shared state, gap, race tabs, disclosures, legacy URLs and zero console errors")
                    page.close()
                browser.close()
        finally:
            (OUTPUT / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
            server.shutdown()
            server.server_close()

    def test_initial_hydration_before_network_data(self):
        server, base = start_server(SlowDataHandler)
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                for width in WIDTHS:
                    for route, section in (("?section=parish&parish=15", "parish"), ("?section=explorer&parish=15&demographic=age", "explorer"), ("?section=overview&parish=15&election=20261212", "overview")):
                        page = browser.new_page(viewport={"width": width, "height": 900})
                        errors = capture_errors(page)
                        finished = []
                        page.on("requestfinished", lambda request: finished.append(request.url))
                        page.goto(base + route, wait_until="domcontentloaded")
                        # Fetches deliberately remain pending: these assertions cannot depend on them.
                        self.assertFalse(any(INITIAL_SOURCES[0] in url for url in finished), (width, route, finished))
                        state = page.evaluate("""section => ({
                            parish: document.querySelector('#resident-parish').value,
                            election: document.querySelector('#resident-election').value,
                            banner: document.querySelector('#resident-takeaway').textContent,
                            rate: document.querySelector('#resident-rate').textContent,
                            content: document.querySelector('#v2-' + section).innerText,
                            comparisonRows: document.querySelectorAll('#parish-compare-content tbody tr').length,
                            explorerRows: document.querySelectorAll('#explorer-result tbody tr').length
                        })""", section)
                        self.assertEqual(state["parish"], "15", state)
                        self.assertNotRegex(state["content"], re.compile(r"\bloading\b", re.I))
                        if section == "parish":
                            self.assertEqual(state["comparisonRows"], 7, state)
                            self.assertIn("Concordia Parish", state["content"])
                        elif section == "explorer":
                            self.assertEqual(state["explorerRows"], 7, state)
                            self.assertIn("Monthly registration only", state["content"])
                        else:
                            self.assertEqual(state["election"], "20261212", state)
                            self.assertEqual(state["rate"], "Pending", state)
                            self.assertIn("December 12", state["banner"])
                            self.assertNotIn("November 3", state["banner"])
                        self.assert_no_overflow(page, (width, route, "initial"))
                        page.wait_for_load_state("networkidle")
                        self.assert_clean(errors, (width, route))
                        page.close()
                    print(f"PASS {width}px: initial parish, age data and December election state before delayed network responses")
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
