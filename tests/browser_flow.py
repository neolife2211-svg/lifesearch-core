"""Run against synthetic in-memory servers only. Optional --screenshots writes README images."""

import secrets
import socket
import sys
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

from lifesearch import Memory
from lifesearch.demo import seed
from lifesearch.web import create_app


def run(browser, lang):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_urlsafe(32)
    url = f"http://127.0.0.1:{port}/"
    with Memory() as mem:
        seed(mem, lang)
        app = create_app(mem, token, write=True, demo=True, lang=lang, port=port)
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="critical",
                access_log=False,
                ws="none",
                proxy_headers=False,
            )
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            page = browser.new_page(
                viewport={"width": 1280, "height": 920},
                locale="ru-RU" if lang == "ru" else "en-US",
            )
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url + "#" + token)
            expect(page.locator("#value")).to_have_text(
                "У отца" if lang == "ru" else "With my father"
            )
            assert page.url == url
            expect(page.locator("#events button")).to_have_count(4)
            expect(page.locator("#source")).to_contain_text("family.txt")
            if lang == "ru":
                page.locator("#theme").click()
            if "--screenshots" in sys.argv:
                with page.expect_response(
                    lambda response: (
                        "/v1/history?" in response.url and "2026-01-25" in response.url
                    )
                ):
                    page.locator("#at").fill("2026-01-25")
                expect(page.locator("#source")).to_contain_text("family.txt")
                page.screenshot(path=f"docs/{lang}.png", full_page=True)
            page.locator("#past").click()
            expect(page.locator("#value")).to_contain_text(
                "сейф" if lang == "ru" else "safe"
            )
            expect(page.locator("#source")).to_contain_text("desk.txt")
            page.locator("#now").click()
            page.locator("#passport").click()
            expect(page.locator("#source")).to_contain_text("travel.md")
            page.locator("#lang").click()
            expect(page.locator("#source")).to_contain_text("travel.md")
            page.locator("#new").click()
            page.locator("#note").fill("Watch is in drawer")
            page.locator("#file").fill("<b>plain source</b>")
            page.locator("#editor button.primary").click()
            expect(page.locator("#value")).to_have_text("In drawer")
            expect(page.locator("#source")).to_contain_text("<b>plain source</b>")
            assert not page.locator("#source b").count()
            for width in (320, 390, 720, 1280):
                page.set_viewport_size(dict(width=width, height=820))
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), width
            assert not errors, errors
            print(
                "PASS",
                lang,
                "timeline, dates, source, language, note, escaping, responsive",
            )
            page.close()
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, channel="msedge" if sys.platform == "win32" else None
        )
        for lang in ("en", "ru"):
            run(browser, lang)
        browser.close()
