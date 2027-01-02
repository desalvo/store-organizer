"""Mobile and desktop reader regression on an ephemeral loopback origin."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
import threading
from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def test(site):
    with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(site))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = f'http://127.0.0.1:{server.server_port}/'
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
                for width in (360, 1280):
                    page = browser.new_page(viewport={'width': width, 'height': 850})
                    failures = []
                    page.on('pageerror', lambda e: failures.append(str(e)))
                    page.on('response', lambda r: failures.append(r.url) if r.status>=400 else None)
                    page.goto(root)
                    assert page.locator('a.card').count() == 4
                    for index, query in enumerate(('usb-c-2m', 'inventree', 'inventree', 'backup')):
                        page.locator('a.card').nth(index).click()
                        page.locator('.find').wait_for()
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        page.evaluate("""() => Promise.all(Array.from(document.images, img => {
                            img.loading = 'eager';
                            return img.decode();
                        }))""")
                        assert page.locator('article img[alt]').count() >= 2
                        assert page.locator('article table, article .flow').count() >= 2
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        search = page.locator('#query')
                        search.fill('impossible-14xy')
                        assert page.locator('#empty').is_visible()
                        search.fill(query)
                        found = page.locator('aside nav a:visible')
                        assert found.count() > 0
                        found.first.click()
                        page.wait_for_url('**/#cap-*')
                        assert page.locator('section:target').is_visible()
                        assert page.evaluate('Math.abs(document.querySelector("section:target").getBoundingClientRect().top)<80')
                        page.locator('.guide-head a').first.click()
                        page.locator('a.card').first.wait_for()
                    assert not failures, failures
                    page.close()
                    print(width,'px, search, empty state, anchors and return navigation OK')
                browser.close()
        finally:
            server.shutdown()


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve())
