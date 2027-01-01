"""Use an isolated HTTPS loopback fixture to check two independent sessions."""

from playwright.sync_api import sync_playwright, expect
import os
import secrets
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Thread
from werkzeug.serving import make_server


def run(origin, pw):
    for engine in os.environ.get("DEVICE_BROWSERS", "chromium").split(","):
        app = getattr(pw, engine)
        browser = app.launch(executable_path=os.getenv("CHROMIUM_BIN") if engine == "chromium" else app.executable_path)
        for lang in ["it", "en", "fr", "de"]:
            phone, tablet = [
                browser.new_context(
                    base_url=origin,
                    ignore_https_errors=True,
                    locale=lang,
                    user_agent="Mobile StoreOrganizerMobile/1",
                    viewport={"width": w, "height": 844},
                    is_mobile=True,
                )
                for w in [360, 820]
            ]
            p, t = phone.new_page(), tablet.new_page()
            for i, page in enumerate((p, t)):
                page.set_default_timeout(10000)
                page.goto("/login")
                page.fill("input[name=username]", "admin")
                page.fill("input[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
                page.select_option("select[name=remember_days]", "7" if i == 0 else "")
                page.fill("[name=device_name]", "Device" + lang)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.click("button[type=submit]")
                page.wait_for_url("**/")
            assert (
                len(
                    [
                        c
                        for c in phone.cookies()
                        if c["name"] == "__Host-so-device" and c["httpOnly"] and c["secure"]
                    ]
                )
                == 1
            )
            assert not any(c["name"] == "__Host-so-device" for c in tablet.cookies())
            phone.clear_cookies(name="session")
            p.goto("/profile/devices")
            expect(p.locator("section.card")).to_contain_text("Device" + lang)
            assert not p.evaluate('document.cookie.includes("so-device")')
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            t.goto("/profile/devices")
            t.click("section.card summary")
            t.click("section.card [name=confirm]")
            expect(t.locator("section.card")).to_have_count(0)
            p.goto("/articles")
            assert "/login" in p.url, p.url
            print(engine, lang, "HTTPS consent, renewal and cross-device revocation passed")
            phone.close()
            tablet.close()
        browser.close()


if __name__ == "__main__":
    with TemporaryDirectory() as work, sync_playwright() as pw:
        # Never connect this test to an externally configured database.
        for key in list(os.environ):
            if key.startswith(("SO_", "ADMIN_")) or key == "SECRET_KEY":
                del os.environ[key]
        os.environ.update(
            SO_DATABASE_BACKEND="sqlite",
            SO_DB_PATH=str(Path(work) / "test.sqlite3"),
            STORE_ORGANIZER_DATA_DIR=str(Path(work) / "data"),
            SO_UPLOAD_DIR=str(Path(work) / "uploads"),
            ADMIN_INITIAL_PASSWORD=secrets.token_urlsafe(24),
            SECRET_KEY=secrets.token_urlsafe(32),
            SO_SESSION_COOKIE_SECURE="1",
        )
        from app import create_app

        with make_server("127.0.0.1", 0, create_app(), ssl_context="adhoc", threaded=True) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run("https://127.0.0.1:" + str(server.server_port), pw)
            finally:
                server.shutdown()
                thread.join()
