"""Exact public entry link regression checks (branch preview, never deploys)."""
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"
try:
 with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in (320,390,768,1440):
        page=browser.new_page(viewport={"width":width,"height":900})
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("console",lambda message:errors.append(message.text) if message.type=="error" else None)
        for suffix in ("","?"):
            page.goto(base+suffix,wait_until="networkidle")
            expect(page.locator("#v2-overview")).to_be_visible()
            expect(page.locator("#v2-legacy")).not_to_have_attribute("open","")
            expect(page.locator("#v2-parish")).to_be_hidden()
            expect(page.locator("#v2-explorer")).to_be_hidden()
            expect(page.locator("#v2-congressional")).to_be_hidden()
            expect(page.locator("#v2-planner")).to_be_hidden()
            expect(page.locator("#v2-library")).to_be_hidden()
            expect(page.locator("#v2-overview")).to_contain_text("2,985,998")
            expect(page.locator("#v2-overview")).to_contain_text("1,500,524")
            assert not parse_qs(urlsplit(page.url).query)
            assert page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"),width
        page.goto(base+"?view=overview&group=all&measure=rate&parish=15#runoffs",wait_until="networkidle")
        expect(page.locator("#v2-legacy")).to_have_attribute("open","")
        expect(page.locator("#runoffs")).to_be_visible()
        expect(page.locator("#civic-parish-select")).to_have_value("15")
        expect(page.locator("#parish-select")).to_have_value("15")
        expect(page.locator("#map-metric")).to_have_value("rate")
        expect(page.locator("#view-overview")).to_have_attribute("aria-selected","true")
        expect(page.locator("#selection-title")).to_contain_text("Concordia Parish")
        assert parse_qs(urlsplit(page.url).query)=={"view":["overview"],"group":["all"],"measure":["rate"],"parish":["15"]}
        assert urlsplit(page.url).fragment=="runoffs"
        expect(page.locator("#runoff-title")).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"),width
        assert not errors,(width,errors)
        print(f"PASS {width}px: root statewide overview; legacy #runoffs, Concordia Parish, original map rate and URL preserved; zero console errors")
        page.close()
    browser.close()
finally:server.shutdown();server.server_close()
