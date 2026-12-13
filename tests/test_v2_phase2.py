"""Cross-check Phase 2 summary, shared results and legacy URL routes."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import csv,json,unittest
ROOT=Path(__file__).resolve().parents[1]
REG=json.loads((ROOT/"data/processed/v2_registration_2026.json").read_text())
GEO=json.loads((ROOT/"data/processed/v2_parish_transfers_2024_2026.json").read_text())
class DataChecks(unittest.TestCase):
 def test_controls(self):
  self.assertEqual(len(REG["rows"]),12)
  for r in REG["rows"]:
   for g in REG["groups"].values():self.assertEqual(sum(r[k] for k in g),r["total"])
  self.assertEqual(len(GEO["parishes"]),64)
  self.assertEqual(GEO["changed"],27)
  v=json.loads((ROOT/"data/processed/v2_vtd_validation.json").read_text())
  with (ROOT/"data/processed/v2_current_precinct_review.csv").open(newline="") as f: precincts=list(csv.DictReader(f))
  with (ROOT/"data/processed/v2_current_precinct_changes.csv").open(newline="") as f: changed=list(csv.DictReader(f))
  self.assertEqual(len(precincts),v["current_precinct_review"]["precinct_rows"])
  self.assertEqual(len({r["precinct_geoid"] for r in precincts}),len(precincts))
  self.assertEqual(changed,[r for r in precincts if r["whole_area_change"]])
  self.assertEqual(len(changed),v["current_precinct_review"]["whole_geometry_changes"])
  self.assertEqual(sum(v["current_precinct_review"]["by_parish"].values()),len(changed))
 def test_live_both_sections(self):
  with sync_playwright() as p:
   browser=p.chromium.launch()
   page=browser.new_page()
   errors=[]
   page.on("pageerror",lambda error:errors.append(str(error)))
   page.on("console",lambda message:errors.append(message.text) if message.type=="error" else None)
   page.add_init_script("Date.now=()=>Date.parse('2026-12-13T19:00:00Z')")
   site="https://tiandrafields-arch.github.io/"
   html=(ROOT/"index.html").read_text()
   page.route(site+"**",lambda r:r.fulfill(path=ROOT/r.request.url.split(site,1)[1].split("?",1)[0]) if r.request.url.split(site,1)[1].split("?",1)[0] and (ROOT/r.request.url.split(site,1)[1].split("?",1)[0]).is_file() else r.fulfill(body=html,content_type="text/html") if not r.request.url.split(site,1)[1].split("?",1)[0] else r.fulfill(status=404))
   jobs=[{"name":"Civic Lens | 20261212 | 5 | 2026-12-13T18:30:00Z | na | unofficial | 791/791 | 24/24 | 63=83500 | 66=60718","conclusion":"success"},{"name":"Civic Lens | 20261212 | 6 | 2026-12-13T18:30:00Z | na | unofficial | 541/541 | 11/11 | 60=62091 | 67=80133","conclusion":"success"}]
   page.route("**/workflows/runoff-results.yml/runs?*",lambda r:r.fulfill(json={"workflow_runs":[{"conclusion":"success","event":"schedule","head_branch":"main","id":123}]}))
   page.route("**/runs/123/jobs?*",lambda r:r.fulfill(json={"jobs":jobs}))
   page.goto(site,wait_until="domcontentloaded")
   expect(page.locator("#v2-election-analysis [data-v2-runoff]")).to_contain_text("83,500",timeout=20000)
   expect(page.locator("#v2-election-analysis [data-v2-runoff]")).to_contain_text("Unofficial (Dec 13 SOS)")
   page.goto(site+"?section=congressional",wait_until="domcontentloaded")
   expect(page.locator("#v2-explorer")).to_be_visible()
   expect(page.locator("#v2-congressional")).to_have_attribute("open","")
   expect(page.locator("#v2-congressional [data-v2-runoff]")).to_contain_text("80,133")
   expect(page.locator("#v2-cd-summary tbody tr")).to_have_count(6)
   expect(page.locator("#v2-cd-age tbody tr")).to_have_count(7)
   expect(page.locator("#v2-parish-transfers tbody tr")).to_have_count(27)
   expect(page.locator("#v2-vtd-review")).to_have_attribute("data-review-ready","true",timeout=20000)
   expect(page.locator("#v2-vtd-review")).to_contain_text("1,064")
   expect(page.locator("#v2-vtd-review")).to_contain_text("0 discordant")
   expect(page.locator("#v2-precinct-parish-review tbody tr")).to_have_count(28)
   # Test all four routes with the narrow viewport widths in the legacy suite.
   for width in (320,390,768,1440):
    page.set_viewport_size({"width":width,"height":844})
    for section in ("overview","parish","explorer","library"):
     page.locator(f'[data-v2-route="{section}"]').click()
     expect(page.locator(f"#v2-{section}")).to_be_visible()
     assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"), (width,section,page.evaluate("document.documentElement.scrollWidth"))

   page.goto(site+"?view=race&group=black&measure=share&parish=17#parish-map",wait_until="domcontentloaded")
   expect(page.locator("#november-archive")).to_have_attribute("open","")
   expect(page.locator("#group-select")).to_have_value("black",timeout=20000)
   self.assertFalse(errors,errors)
   browser.close()
if __name__=="__main__":unittest.main()
