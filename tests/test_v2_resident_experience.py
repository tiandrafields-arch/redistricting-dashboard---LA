"""Resident UX: exact URLs, neighbor controls, data scope, exports, and mobile errors."""
import csv,json,threading,unittest
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
class Resident(unittest.TestCase):
 def test_neighbors(self):
  import sys
  sys.path.insert(0,str(ROOT/"scripts"))
  from build_v2_parish_neighbors import build
  d=build()
  self.assertEqual(d,json.loads((ROOT/"data/processed/v2_parish_neighbors.json").read_text()))
  self.assertEqual(d["neighbors"]["15"],["05","13","39","54","63"])
 def test_browser(self):
  server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT)))
  threading.Thread(target=server.serve_forever,daemon=True).start()
  url=f"http://127.0.0.1:{server.server_port}/"
  try:
   with sync_playwright() as p:
    b=p.chromium.launch()
    for width in (320,390,768,1440):
     page=b.new_page(viewport={"width":width,"height":900},accept_downloads=True)
     errors=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
     page.goto(url,wait_until="networkidle")
     expect(page.locator("html")).to_have_attribute("data-v2-data","ready",timeout=20000)
     expect(page.locator("#v2-overview")).to_be_visible()
     expect(page.locator("#resident-kpis article")).to_have_count(3)
     expect(page.locator("#resident-chart")).to_be_visible()
     expect(page.locator("#resident-rate")).to_have_text("50.25%")
     expect(page.locator("[data-resident-parish]")).to_have_count(1)
     expect(page.locator("[data-resident-election]")).to_have_count(1)
     expect(page.locator("#resident-comparison-label")).to_have_text("Participation gap")
     expect(page.locator("#resident-comparison")).to_have_text("1,485,474")
     expect(page.locator("#resident-comparison-note")).to_have_text("49.75% of registered voters did not vote")
     assert not parse_qs(urlsplit(page.url).query)
     expect(page.locator("#resident-parish option")).to_have_count(65)
     page.locator("#resident-parish").select_option("15")
     expect(page.locator("#resident-rate")).to_have_text("49.04%")
     expect(page.locator("#resident-comparison-label")).to_have_text("Statewide comparison")
     expect(page.locator("#resident-comparison")).to_have_text("1.21 pp")
     expect(page.locator("#resident-takeaway")).to_contain_text("Concordia Parish")
     expect(page.locator("#resident-takeaway")).to_contain_text("below")
     expect(page.locator("#resident-shift")).to_have_text("Pending")
     page.reload(wait_until="networkidle")
     expect(page.locator("#v2-overview")).to_be_visible()
     expect(page.locator("#resident-parish")).to_have_value("15")
     page.locator('[data-v2-route="parish"]').click()
     expect(page.locator("#parish-compare-content")).to_have_attribute("data-neighbors-ready","true")
     expect(page.locator("#parish-compare-content tbody tr")).to_have_count(7)
     expect(page.locator("#parish-compare-content")).to_contain_text("Avoyelles Parish")
     page.locator("#comparison-extra").fill("East Baton Rouge Parish");page.locator("#comparison-add").click()
     expect(page.locator("#parish-compare-content tbody tr")).to_have_count(8)
     page.locator("#comparison-reset").click();expect(page.locator("#parish-compare-content tbody tr")).to_have_count(7)
     page.locator('[data-v2-route="overview"]').click()
     page.locator("#resident-election").select_option("20261212")
     expect(page.locator("#resident-rate")).to_have_text("Pending")
     page.locator("#v2-overview .resident-bridge a").click()
     expect(page.locator("#v2-explorer")).to_be_visible()
     expect(page.locator("#resident-parish")).to_have_value("15")
     expect(page.locator("#resident-election")).to_have_value("20261212")
     expect(page.locator("#explorer-export")).to_be_disabled()
     page.locator("#resident-election").select_option("20261103")
     page.locator("#v2-equity-dimension").select_option("race")
     expect(page.locator("#explorer-result tbody tr")).to_have_count(3)
     with page.expect_download() as dl:page.locator("#explorer-export").click()
     with dl.value.path().open(newline="") as stream:rows=list(csv.DictReader(stream))
     self.assertEqual(len(rows),3);self.assertEqual({r["parish_code"] for r in rows},{"15"})
     self.assertEqual(sum(int(r["participated"]) for r in rows),5918)
     self.assertEqual({r["source_date"] for r in rows},{"2026-11-14"})
     page.locator("#v2-equity-dimension").select_option("sex")
     expect(page.locator("#explorer-result")).to_contain_text("Election Day excluded")
     page.locator("#v2-equity-dimension").select_option("age")
     expect(page.locator("#explorer-result tbody tr")).to_have_count(7)
     expect(page.locator("#explorer-result")).to_contain_text("Monthly registration only")
     for section in ("overview","parish","explorer","library"):
      page.locator(f'[data-v2-route="{section}"]').click()
      expect(page.locator(f"#v2-{section}")).to_be_visible()
      self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"),(width,section))
     for alias in ("congressional","planner"):
      page.goto(url+f"?section={alias}&parish=15&cycle=2028",wait_until="networkidle")
      expect(page.locator("#v2-explorer")).to_be_visible()
      expect(page.locator(f"#v2-{alias}")).to_have_attribute("open","")
      expect(page.locator("#resident-parish")).to_have_value("15")
      assert parse_qs(urlsplit(page.url).query)["section"]==[alias]
      assert page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"),(width,alias)
     page.goto(url+"?view=overview&group=all&measure=rate&parish=15#runoffs",wait_until="networkidle")
     expect(page.locator("#v2-legacy")).to_have_attribute("open","")
     expect(page.locator("#selection-title")).to_contain_text("Concordia Parish")
     expect(page.locator("#map-metric")).to_have_value("rate")
     expect(page.locator("#runoff-title")).to_be_in_viewport()
     self.assertEqual(parse_qs(urlsplit(page.url).query),{"view":["overview"],"group":["all"],"measure":["rate"],"parish":["15"]})
     self.assertEqual(urlsplit(page.url).fragment,"runoffs")
     self.assertFalse(errors,(width,errors))
     print(f"PASS {width}px: resident, neighbors, shared filters, CSV, aliases, Concordia and zero console errors")
     page.close()
    b.close()
  finally:server.shutdown();server.server_close()
if __name__=="__main__":unittest.main()
