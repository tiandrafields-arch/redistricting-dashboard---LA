"""Branch-only Version 2 routing and participation checks."""
from pathlib import Path
import http.server, socketserver, threading, tempfile
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**k): super().__init__(*a,directory=str(ROOT),**k)
with socketserver.TCPServer(("127.0.0.1",0),Handler) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_address[1]}/"
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(accept_downloads=True)
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("console",lambda message:errors.append(message.text) if message.type=="error" else None)
        page.goto(base,wait_until="domcontentloaded")
        expect(page.locator("html")).to_have_attribute("data-v2-data","ready",timeout=20000)
        expect(page.locator("[data-v2-route]")).to_have_count(4)
        expect(page.locator("#v2-overview")).to_be_visible()
        assert "1,500,524" in page.locator("#v2-overview").inner_text()
        page.goto(base+"?section=planner",wait_until="domcontentloaded")
        expect(page.locator("#v2-explorer")).to_be_visible()
        expect(page.locator("#v2-planner")).to_have_attribute("open","")
        assert "1,485,474" in page.locator("#v2-election-analysis").text_content()
        expect(page.locator("#v2-planner")).to_be_visible()
        expect(page.locator("#v2-priority-table tbody tr")).to_have_count(64)
        first=page.locator("#v2-priority-table tbody tr").first
        last=page.locator("#v2-priority-table tbody tr").last
        assert int(first.locator("td").nth(3).inner_text().replace(",",""))>=int(last.locator("td").nth(3).inner_text().replace(",",""))
        page.locator("#v2-sort").select_option("turnout")
        assert float(first.locator("td").nth(4).inner_text().rstrip("%"))<=float(last.locator("td").nth(4).inner_text().rstrip("%"))
        page.locator("#v2-parish-search").fill("East Baton Rouge")
        expect(page.locator("#v2-priority-table tbody tr")).to_have_count(1)
        page.locator("#v2-cycle").select_option("2028")
        page.locator("#resident-parish").select_option("17")
        page.locator("#v2-goal").fill("65")
        expect(page.locator("#v2-goal-readout")).to_contain_text("Goal participants")
        with page.expect_download() as result:
            page.locator("#v2-export").click()
        assert result.value.suggested_filename=="civic_lens_parish_participation_2028.csv"
        data=result.value.path().read_text()
        assert "East Baton Rouge" in data and '"2026-11-03"' in data
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#v2-goal")).to_have_value("65",timeout=20000)
        expect(page.locator("#v2-cycle")).to_have_value("2028")
        page.goto(base+"?view=race&group=black&measure=share&parish=17#parish-map",wait_until="domcontentloaded")
        expect(page.locator("#v2-legacy")).to_have_attribute("open","")
        expect(page.locator("#november-archive")).to_have_attribute("open","")
        expect(page.locator("#view-race")).to_have_attribute("aria-selected","true",timeout=20000)
        expect(page.locator("#group-select")).to_have_value("black")
        page.locator('[data-v2-route="library"]').click()
        expect(page.locator("#v2-library")).to_be_visible()
        assert "view=race" in page.url and "group=black" in page.url and "measure=share" in page.url and "parish=17" in page.url
        page.go_back()
        expect(page.locator("#november-archive")).to_have_attribute("open","")
        page.goto(base+"?section=congressional",wait_until="domcontentloaded")
        expect(page.locator("#v2-congressional")).to_be_visible()
        page.locator("#v2-congressional a[href='#district-boundaries']").click()
        expect(page.locator("#district-boundaries")).to_be_visible()
        assert not errors,errors
        browser.close()
        print("PASS: V2 navigation, legacy query state, parish ranking, cycle and local goals, CSV export")
