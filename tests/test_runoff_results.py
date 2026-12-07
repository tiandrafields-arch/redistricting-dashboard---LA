"""Check the state record parser and election night panels with fixed test cases."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect_runoff_results as source


def state_feeds(mode):
    dates = {"Dates": {"Date": [{"ElectionDate": source.ELECTION, "ResultsOfficial": "1" if mode == "official" else "0"}]}}
    metadata = []
    races = []
    for district, (race_id, candidates) in source.RACES.items():
        meta = [{"ID": i, "Desc": item[0]} for i, item in candidates.items()]
        complete = mode in {"complete", "official"}
        precincts = 791 if district == "5" else 541
        absentee = 24 if district == "5" else 11
        totals = (0, 0) if mode == "waiting" else (80, 20)
        votes = [{"ID": i, "VoteTotal": str(v)} for i, v in zip(candidates, totals)]
        metadata.append({"ID": race_id, "Choice": meta})
        races.append({"ID": race_id, "Choice": votes, "PrecinctsReporting": str(precincts if complete else 0),
                      "PrecinctsExpected": str(precincts), "NumAbsenteeReporting": str(absentee if complete else 0 if mode == "waiting" else 1),
                      "NumAbsenteeExpected": str(absentee)})
    return dates, {"Races": {"Race": metadata}}, {"Races": {"VersionDateTime": "1900-01-01T00:00:00", "Race": races}}


def snapshot(mode):
    return source.collect(*state_feeds(mode), datetime(2026, 12, 13, 3, 45, tzinfo=timezone.utc))


class SourceTests(unittest.TestCase):
    def test_time_and_roster(self):
        checked = datetime(2026, 12, 13, 4, tzinfo=timezone.utc)
        self.assertIsNone(snapshot("waiting")["updated"])
        self.assertEqual(source.results_time("2026-12-12T21:19:44.114", checked), "2026-12-13T03:19:44Z")
        a, b, c = state_feeds("partial")
        b["Races"]["Race"][0]["Choice"][0]["Desc"] = "Unexpected choice"
        with self.assertRaises(ValueError):
            source.collect(a, b, c, checked)

    def test_static_html_uses_reviewed_snapshot(self):
        original = '<section id="runoff-status-5"></section><section id="runoff-status-6"></section>'
        published = source.update_html(original, snapshot("official"))
        self.assertEqual(published.count("Official results</h4>"), 2)
        self.assertEqual(published.count("80%"), 2)
        self.assertIn("December 12, 2026", published)
        self.assertEqual(source.update_html(published, snapshot("official")), published)

    def test_inconsistent_release(self):
        a, b, c = state_feeds("partial")
        a["Dates"]["Date"][0]["ResultsOfficial"] = "1"
        with self.assertRaises(ValueError):
            source.collect(a, b, c, datetime.now(timezone.utc))
        a["Dates"]["Date"][0]["ResultsOfficial"] = "0"
        c["Races"]["Race"][1]["PrecinctsReporting"] = "999"
        with self.assertRaises(ValueError):
            source.collect(a, b, c, datetime.now(timezone.utc))


class DisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def check(self, mode):
        page = self.browser.new_page(viewport={"width": 320, "height": 800})
        try:
            page.add_init_script("Date.now = () => Date.parse('2026-12-13T03:50:00Z')")
            dated = json.loads((ROOT / "data/processed/runoff_results_20261212.json").read_text())
            html = "".join(f'<section id="runoff-status-{d}"></section>' for d in source.RACES)
            html = source.update_html(html, dated) + '<script src="/assets/runoff-results.js"></script>'
            site = "http://localhost:19456/"
            requests = []
            page.on("request", lambda request: requests.append(request.url))
            page.route(site, lambda route: route.fulfill(body=html, content_type="text/html"))
            page.route("**/assets/runoff-results.js", lambda route: route.fulfill(path=ROOT / "assets/runoff-results.js", content_type="application/javascript"))
            if mode == "failure":
                page.route("**/data/processed/runoff_results_20261212.json", lambda route: route.fulfill(status=503, body="Unavailable"))
            else:
                page.route("**/data/processed/runoff_results_20261212.json", lambda route: route.fulfill(json=snapshot(mode)))
            page.goto(site, wait_until="networkidle")
            self.assertTrue(all(url.startswith(site) for url in requests))
            self.assertEqual(sum(url.endswith("runoff_results_20261212.json") for url in requests), 1)
            for district in ("5", "6"):
                panel = page.locator("#runoff-status-" + district)
                title = panel.locator("h4").inner_text()
                if mode in ("waiting", "failure"):
                    self.assertEqual(title, "Awaiting results")
                    self.assertEqual(panel.locator("table").count(), 0)
                else:
                    self.assertEqual(title, "Official results" if mode == "official" else "Unofficial returns")
                    rows = panel.locator("tbody tr").all_inner_texts()
                    self.assertIn("80%", rows[0])
                    self.assertIn("20%", rows[1])
                    self.assertIn("no results update time", panel.inner_text())
                if mode == "complete":
                    self.assertIn("still lists these returns as unofficial", panel.inner_text())
                if mode == "failure":
                    self.assertIn("published snapshot", panel.inner_text())
                if mode == "partial":
                    self.assertIn("0 of ", panel.inner_text())
                    self.assertIn("1 of ", panel.inner_text())
        finally:
            page.close()

    def test_published_jobs_and_archive(self):
        site = "https://tiandrafields-arch.github.io/"
        run = {"conclusion": "success", "event": "schedule", "head_branch": "main", "id": 100}
        for mode in ("waiting", "partial", "complete", "official", "failure", "archive"):
            with self.subTest(mode=mode):
                page = self.browser.new_page()
                try:
                    archive = mode == "archive"
                    now = "2027-01-10T14:00:00Z" if archive else "2026-12-13T04:00:00Z"
                    page.add_init_script("Date.now = () => Date.parse(" + json.dumps(now) + ")")
                    publications = []
                    page.on("request", lambda req: publications.append(req.url))
                    dated = json.loads((ROOT / "data/processed/runoff_results_20261212.json").read_text())
                    if archive:
                        dated = snapshot("official")
                        dated["checked"] = "2027-01-08T22:00:00Z"
                    html = "".join(f'<section id="runoff-status-{d}"></section>' for d in source.RACES)
                    html = source.update_html(html, dated) + '<script src="/assets/runoff-results.js"></script>'
                    page.route(site, lambda route: route.fulfill(body=html, content_type="text/html"))
                    page.route("**/assets/runoff-results.js", lambda route: route.fulfill(path=ROOT / "assets/runoff-results.js", content_type="application/javascript"))
                    page.route("**/data/processed/runoff_results_20261212.json", lambda route: route.fulfill(json=dated))
                    page.route("**/workflows/runoff-results.yml/runs?*", lambda route: route.fulfill(json={"workflow_runs": [run]}))
                    live = [] if mode == "failure" else source.public_job_labels(snapshot("partial" if archive else mode))["include"]
                    jobs = [{"name": job["label"], "conclusion": "success"} for job in live]
                    page.route("**/runs/100/jobs?*", lambda route: route.fulfill(json={"jobs": jobs}))
                    page.goto(site, wait_until="networkidle")
                    from urllib.parse import parse_qs, urlparse
                    indexes = [p for p in publications if "/workflows/runoff-results.yml/runs?" in p]
                    self.assertEqual(len(indexes), 1)
                    self.assertEqual(parse_qs(urlparse(indexes[0]).query)["created"], ["2026-12-07..2027-01-08"])
                    for district in ("5", "6"):
                        panel = page.locator("#runoff-status-" + district)
                        title = panel.locator("h4").inner_text()
                        if mode in ("waiting", "failure"):
                            self.assertEqual(title, "Awaiting results")
                        elif mode == "official" or archive:
                            self.assertEqual(title, "Official results")
                        else:
                            self.assertEqual(title, "Unofficial returns")
                        if mode == "failure":
                            self.assertIn("last verified snapshot", panel.inner_text())
                        elif mode != "waiting":
                            self.assertIn("80%", panel.inner_text())
                        if archive:
                            self.assertIn("Jan 8, 2027", panel.inner_text())
                finally:
                    page.close()

    def test_returns_and_outage(self):
        for mode in ("waiting", "partial", "complete", "official", "failure"):
            with self.subTest(mode=mode):
                self.check(mode)


if __name__ == "__main__":
    unittest.main()
