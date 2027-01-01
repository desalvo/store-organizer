"""Use two additional inventories on the disposable CI installation."""

import os

from playwright.sync_api import expect, sync_playwright


def exercise(browser, width):
    context = browser.new_context(
        locale="it-IT", base_url="http://127.0.0.1:8000", viewport={"width": width, "height": 844}
    )
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto("/login")
    page.fill("input[name=username]", "admin")
    page.fill("input[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
    page.click("button[type=submit]")
    expect(page.locator("h1")).to_have_text("Panoramica")
    code = "STORE" + str(width)
    initial = page.locator("meta[name=csrf-token]").get_attribute("content")
    assert context.request.post(
        "/api/articles/manual",
        headers={"X-CSRFToken": initial},
        data=dict(barcode=code, name="Sensore", quantity=8),
    ).ok
    page.goto("/admin/warehouses")
    create = page.locator('form:has(input[value="create"])')
    create.locator("[name=name]").fill("Lab " + code)
    create.locator("button").click()
    expect(page.locator(".depot-picker option", has_text=code)).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if width < 900:
        page.locator("#nav-toggle").click()
    page.locator(".depot-picker select").select_option(label="Lab " + code)
    page.locator(".depot-picker button").click()
    expect(page.locator("h1")).to_have_text("Panoramica")
    expect(page.locator(".depot-picker select option:checked")).to_have_text("Lab " + code)
    if width < 900:
        expect(page.locator(".depot-phone")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    # Exercise the same fetch adapter as manual creation, without vendor lookups.
    def attempt():
        page.evaluate(
            """code => {
            const data = new FormData();
            data.set('name','Versione locale');
            data.set('barcode',code);
            data.set('quantity','2');
            window.result = fetch('/api/articles/manual', {method:'POST', body:data,
              headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content}})
              .then(async r=>({status:r.status, article:(await r.json()).article}));
        }""",
            code,
        )
        expect(page.locator("#catalog-choice")).to_be_visible()

    attempt()
    page.locator("#catalog-choice button").last.click()
    assert page.evaluate("window.result")["status"] == 409
    attempt()
    share = width >= 900
    page.locator("#catalog-choice button").nth(0 if share else 1).click()
    item = page.evaluate("window.result")["article"]
    assert item["catalog_shared"] == share and item["quantity"] == 2
    assert item["name"] == ("Sensore" if share else "Versione locale")
    assert not errors, errors
    context.close()
    print("Warehouse selection and confirmation OK", width)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        try:
            for viewport in (1366, 390):
                exercise(browser, viewport)
        finally:
            browser.close()
