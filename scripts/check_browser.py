"""Exercise the packaged release in Chrome. Requires playwright and installed Chrome."""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path, default=ROOT / ".qa")
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    site = ROOT / "dist"
    payload = json.loads((site / "public/dashboard.json").read_text(encoding="utf-8"))
    ids = {r["vacancy_id"] for r in payload["vacancies"]}
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(site)))
    threading.Thread(target=http.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{http.server_port}/"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1440, "height": 960}, locale="ru-RU")
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
            page.goto(url)
            links = page.locator(".cl-table-link")
            expect(links).to_have_count(len(ids))
            for width in (1440, 1024, 701, 699, 390, 320):
                page.set_viewport_size({"width": width, "height": 920})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                page.evaluate("window.scrollTo(0, 0)")
                if width in (1440, 390):
                    page.screenshot(path=args.screenshots / f"overview-{width}.png")
                page.locator(".cl-priority a").first.click()
                expect(page.locator(".cl-back-link").first).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                if width == 1440:
                    page.screenshot(path=args.screenshots / "detail.png")
                page.go_back()
                expect(links).to_have_count(len(ids))
            page.set_viewport_size({"width": 1280, "height": 900})
            for button in page.locator(".cl-filter").all():
                button.click()
                expect(button).to_have_attribute("aria-pressed", "true")
                if links.count():
                    filtered = links.count()
                    links.first.click()
                    page.go_back()
                    expect(links).to_have_count(filtered)
            page.goto(url)
            expect(links).to_have_count(len(ids))
            addresses = links.evaluate_all("els => els.map(el => el.href)")
            for address in addresses:
                page.goto(address)
                expect(page.locator(".cl-back-link").first).to_be_visible()
                page.reload()
                expect(page.locator(".cl-back-link").first).to_be_visible()
            page.goto(url)
            brief = page.locator("[data-toggle-brief]").first
            brief.click()
            expect(brief).to_have_attribute("aria-expanded", "true")
            brief.click()
            page.locator(".cl-priority a").first.click()
            for section in page.locator("details.cl-disclosure").all():
                section.locator("summary").click()
                expect(section).to_have_attribute("open", "")
            page.route("**/public/insights.json", lambda route: route.fulfill(status=404, body=""))
            page.reload()
            expect(page.locator(".cl-back-link").first).to_be_visible()
            page.goto(url + "#vacancy/missing")
            expect(page.get_by_role("heading", name="Вакансия не найдена")).to_be_visible()
            page.route("**/public/dashboard.json", lambda route: route.fulfill(status=503, body=""))
            page.goto(url)
            retry = page.get_by_role("button", name="Повторить загрузку")
            expect(retry).to_be_visible()
            page.unroute("**/public/dashboard.json")
            retry.click()
            expect(links).to_have_count(len(ids))
            page.route("**/public/dashboard.json", lambda route: route.fulfill(json={**payload, "vacancies": []}))
            page.reload()
            expect(page.get_by_text("В портфеле пока нет вакансий").first).to_be_visible()
            assert not errors, errors
            browser.close()
            print(f"Verified {len(ids)} detail routes, filters, history, 6 widths and console")
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    main()
