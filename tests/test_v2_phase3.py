"""Phase 3 source controls, calendar selection, geography filters and audit loader."""
import csv,json,threading,unittest
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
from urllib.parse import parse_qs,urlsplit
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/"data/processed"
class Phase3(unittest.TestCase):
 def test_data(self):
  p=json.loads((D/"v2_fixed_census_population.json").read_text())
  for k,total in (("pop_2024",4657757),("pop_2026",4657757),("vap_2024",3570548),("vap_2026",3570548)):
   self.assertEqual(sum(r[k] for r in p["rows"]),total)
  for year in (2024,2026):
   self.assertEqual(sum(r[f"black_vap_{year}"] for r in p["rows"]),1115769)
   self.assertEqual(sum(r[f"white_vap_{year}"] for r in p["rows"]),2124511)
   self.assertEqual(sum(r[f"remaining_vap_{year}"] for r in p["rows"]),330268)
   for r in p["rows"]:
    self.assertEqual(sum(r[f"{k}_vap_{year}"] for k in ("white","black","remaining")),r[f"vap_{year}"])
  self.assertEqual(p["rows"][4]["black_vap_change"],37371)
  self.assertEqual(p["rows"][5]["black_vap_change"],-172173)
  g=json.loads((D/"v2_boundary_education.json").read_text())
  self.assertEqual(len(g["parishes"]),64);self.assertEqual(len(g["precincts"]),3574)
  self.assertEqual(sum(x["changed"] for x in g["parishes"].values()),1064)
  self.assertEqual(sum(x["changed"]>0 for x in g["parishes"].values()),28)
  self.assertEqual(g["parishes"]["17"]["changed"],135)
  self.assertEqual(sum(x["status"]=="unresolved" for x in g["precincts"]),1)
  c=json.loads((D/"v2_election_calendar_2027_2028.json").read_text())
  self.assertEqual(len(c["rows"]),10)
  self.assertIn("2027-10-09",[r["election"] for r in c["rows"]])
  self.assertIn("2028-11-07",[r["election"] for r in c["rows"]])
 def test_browser(self):
  server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
  threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as p:
    b=p.chromium.launch();page=b.new_page(accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.on("console",lambda message:errors.append(message.text) if message.type=="error" else None)
    url=f"http://127.0.0.1:{server.server_port}/"
    page.goto(url+"?section=planner&cycle=2027",wait_until="domcontentloaded")
    expect(page.locator("html")).to_have_attribute("data-v2-data","ready",timeout=20000)
    expect(page.locator('[data-calendar-cycle="2027"]')).to_be_visible()
    expect(page.locator('[data-calendar-cycle="2028"]')).to_be_hidden()
    # Back restores the calendar from the URL even when the selector's listener runs later.
    page.locator('[data-v2-route="overview"]').click()
    page.locator('[data-v2-route="explorer"]').click()
    page.locator("#v2-cycle").select_option("2028")
    expect(page.locator('[data-calendar-cycle="2028"]')).to_be_visible()
    page.go_back(wait_until="domcontentloaded")
    self.assertEqual(parse_qs(urlsplit(page.url).query)["cycle"],["2027"])
    expect(page.locator("#v2-cycle")).to_have_value("2027")
    self.assertFalse(page.locator('[data-calendar-cycle="2027"]').evaluate("node=>node.hidden"))
    self.assertTrue(page.locator('[data-calendar-cycle="2028"]').evaluate("node=>node.hidden"))
    page.locator('[data-v2-route="explorer"]').click()
    expect(page.locator('[data-calendar-cycle="2027"]')).to_be_visible()
    expect(page.locator('[data-calendar-cycle="2028"]')).to_be_hidden()
    page.locator("#v2-cycle").select_option("2028")
    expect(page.locator('[data-calendar-cycle="2028"]')).to_be_visible()
    page.locator("#v2-boundary-filter").select_option("changed")
    expect(page.locator("#v2-priority-table tbody tr")).to_have_count(28)
    page.locator("#v2-parish-search").fill("East Baton Rouge")
    expect(page.locator("#v2-priority-table")).to_contain_text("135 whole changes")
    with page.expect_download() as result:page.locator("#v2-export").click()
    self.assertIn("whole_geometry_changes",result.value.path().read_text())
    page.locator("#resident-parish").select_option("17")
    expect(page.locator("#v2-precinct-table")).to_contain_text("135 matching",timeout=20000)
    # Election and demographic changes share context without resetting saved planning inputs.
    page.locator("#v2-goal").fill("65")
    page.locator("#v2-activity-goal").fill("12")
    page.locator("#v2-activity-done").fill("3")
    page.locator("#resident-election").select_option("20261212")
    expect(page.locator("#v2-goal")).to_have_value("65")
    expect(page.locator("#v2-activity-goal")).to_have_value("12")
    expect(page.locator("#v2-activity-done")).to_have_value("3")
    page.locator("#resident-election").select_option("20261103")
    page.locator("#v2-equity-dimension").select_option("race")
    expect(page.locator("#v2-goal")).to_have_value("65")
    expect(page.locator("#v2-activity-goal")).to_have_value("12")
    expect(page.locator("#v2-activity-done")).to_have_value("3")
    expect(page.locator("#v2-goal-readout")).to_contain_text("3 of 12")
    page.locator("#v2-precinct-status").select_option("unresolved")
    expect(page.locator("#v2-precinct-table")).to_contain_text("0 matching")
    for width in (320,390,768,1440):
     page.set_viewport_size({"width":width,"height":844})
     for section in ("overview","parish","explorer","library"):
      page.locator(f'[data-v2-route="{section}"]').click()
      expect(page.locator(f"#v2-{section}")).to_be_visible()
      self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth+1"),(width,section))
      if section=="explorer":
       if page.locator("#v2-congressional").get_attribute("open") is None:page.locator("#v2-congressional > summary").click()
       expect(page.locator("#v2-racial-vap tbody tr")).to_have_count(8)
       expect(page.locator("#v2-racial-vap")).to_contain_text("198,366")
       expect(page.locator("#v2-racial-vap")).to_contain_text("145,838")
    expect(page.locator("#v2-data-catalog tbody tr")).to_have_count(11)
    expect(page.locator("#v2-library [data-v2-december-turnout]")).to_contain_text("Audit pending")
    # Invalid data never replaces pending state with invented turnout.
    page.route("**/v2_december_turnout_20261212.json*",lambda r:r.fulfill(json={"schema":1,"election":"2026-12-12","status":"audited","statewide":{"registered":10,"voted":11}}))
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#v2-library [data-v2-december-turnout]")).to_contain_text("failed validation")
    page.unroute("**/v2_december_turnout_20261212.json*")
    # A synthetic, explicitly reviewed and reconciling fixture verifies the future rendering path.
    fixture={"schema":1,"election":"2026-12-12","status":"audited","reviewed":True,"audit_date":"2026-12-27","denominator_scope":"TEST fixture only","sources":[{"url":"https://electionstatistics.sos.la.gov/Data/Post_Election_Statistics/statewide/2026_1212_sta.xlsx","sha256":"a"*64},{"url":"https://electionstatistics.sos.la.gov/Data/Post_Election_Statistics/parish/2026_1212_par.xlsx","sha256":"b"*64}],"statewide":{"registered":100,"voted":50},"parishes":[{"parish_code":"17","name":"Test Parish","registered":100,"voted":50}]}
    page.route("**/v2_december_turnout_20261212.json*",lambda r:r.fulfill(json=fixture))
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#v2-library [data-v2-december-turnout]")).to_contain_text("50.00%")
    self.assertFalse(errors,errors)
    b.close()
  finally:server.shutdown();server.server_close()
if __name__=="__main__":unittest.main()
