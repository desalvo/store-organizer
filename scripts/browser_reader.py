"""Check the real reader UI with deterministic responses and no external traffic."""
import os
from playwright.sync_api import expect, sync_playwright

PN = "32013-003500-100-RS"


def exercise(browser, width):
    ctx = browser.new_context(base_url="http://127.0.0.1:8000", locale="it-IT",
                              viewport={"width":width, "height":740}, is_mobile=width<600, has_touch=width<600)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto("/login")
    page.fill("[name=username]", "admin")
    page.fill("[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
    page.click("button[type=submit]")
    expect(page.locator("h1")).to_have_text("Panoramica")
    headers = {"X-CSRFToken":page.locator("meta[name=csrf-token]").get_attribute("content")}
    for key in ("ebay","aliexpress"):
        r = ctx.request.post("/admin/plugins", headers=headers, form=dict(op="enable",key=key))
        assert r.ok
    page.goto("/reader")
    mode = page.locator("#reader [name=mode]")
    code = page.locator("#reader [name=code]")
    status = page.locator("#reader-result")
    mode.select_option("ebay")
    code.fill("Testo con spazi")
    page.click("#reader [type=submit]")
    expect(status).to_contain_text("Usa un PN")
    expect(status).to_be_in_viewport()
    responses = []
    def fixture(route):
        data = route.request.post_data
        responses.append(data)
        if "confirm_product" in data:
            route.fulfill(json={"error":"Scheda controllata"})
        elif "aliexpress" in data:
            route.fulfill(json=dict(error="Verifica nel browser", public=True,
                                    market_url="https://it.aliexpress.com/w/wholesale-"+PN+".html",products=[]))
        else:
            route.fulfill(json=dict(error="Controlla la corrispondenza e conferma il prodotto.", public=True,
                                    market_url="https://www.ebay.it/sch/i.html?_nkw="+PN,
                                    products=[dict(name="Connettore "+PN, proof="signed-preview", url="https://www.ebay.it/itm/123456789012")]))
    page.route("**/api/reader", fixture)
    code.fill(PN)
    code.press("Enter")
    confirm = status.get_by_role("button", name="Conferma e importa")
    expect(confirm).to_be_visible()
    expect(status.locator("strong")).to_contain_text(PN)
    expect(status.locator("strong")).to_be_in_viewport()
    assert len(responses)==1 and "confirm_product" not in responses[0]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    confirm.click()
    expect(status).to_have_text("Scheda controllata")
    assert PN in responses[-1] and "confirm_product" in responses[-1]
    assert "api_proof" in responses[-1] and "signed-preview" in responses[-1]
    mode.select_option("aliexpress")
    expect(code).to_have_value(PN)
    expect(confirm).to_have_count(0)
    page.check("#reader-tab")
    code.press("Tab")
    expect(status.locator("strong")).to_contain_text("AliExpress")
    expect(status.locator("strong")).to_be_in_viewport()
    assert PN in status.locator("a").first.get_attribute("href")
    expect(status.locator("input")).to_be_visible()
    assert len(responses)==3 and not errors, errors
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    ctx.close()
    print("Reader", width, "OK")


if __name__ == "__main__":
    with sync_playwright() as pw:
        engine = os.getenv("READER_BROWSER", "chromium")
        app = getattr(pw, engine)
        browser = app.launch(executable_path=os.getenv("CHROMIUM_BIN") if engine=="chromium" else app.executable_path)
        try:
            for width in (390, 1440):
                exercise(browser, width)
        finally:
            browser.close()
