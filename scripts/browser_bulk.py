"""Verify bulk editing on a disposable container after the legacy restart checks."""
import os
import uuid

from playwright.sync_api import expect, sync_playwright


def parent_paths(page):
    parent = page.locator("#new-category [name=parent_id]")
    labels = parent.locator("option").all_text_contents()
    assert labels[0] == "Nessuna · categoria principale"
    assert all(label.strip() for label in labels), labels
    return labels[1:]


def exercise(browser, width):
    context = browser.new_context(locale="it-IT", base_url="http://127.0.0.1:8000",
                                  viewport={"width": width, "height": 844})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("/login")
    page.fill("input[name=username]", "admin")
    page.fill("input[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
    page.click("button[type=submit]")
    expect(page.locator("h1")).to_have_text("Panoramica")
    page.goto("/reader")
    camera = page.locator('[for="reader-camera"]')
    expect(camera).to_have_css("color", "rgb(255, 255, 255)")
    expect(camera).to_have_css("background-color", "rgb(11, 87, 68)")
    expect(camera).to_have_css("font-size", "16px")
    expect(page.locator('[for="reader-file"]')).to_have_css("color", "rgb(21, 57, 50)")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    headers = {"X-CSRFToken": page.locator("meta[name=csrf-token]").get_attribute("content")}
    group = "K" + uuid.uuid4().hex[:8]
    label = "Armadio " + group
    dest = context.request.post("/api/locations", headers=headers, form={"name":label, "position":"Banco"})
    assert dest.ok
    uid = dest.json()["uid"]
    for i, name in enumerate(["Multimetro digitale", "Sonda di temperatura"]):
        response = context.request.post("/api/articles/manual", headers=headers,
                                        data=dict(barcode=group+str(i), name=name, category=group,
                                                  quantity=3, serial_numbers="S1\nS2\nS3" if not i else ""))
        assert response.ok, response.status
    mode = "grid" if width < 600 else "list"
    page.goto(f"/articles?q=categoria:{group}&view={mode}")
    checks = page.locator(".stock-item .bulk-choice input")
    expect(checks).to_have_count(2)
    choice = page.locator(".stock-item .bulk-choice").first
    for box in (checks.first, page.locator("#bulk-selection [data-select-page]")):
        size = box.bounding_box()
        assert 16 <= size["width"] == size["height"] <= 18, size
    target = choice.bounding_box()
    assert min(target["width"], target["height"]) >= 44, target
    # The surrounding label stays clickable outside the visible square.
    choice.click(position={"x": 6, "y": 22})
    expect(checks.first).to_be_checked()
    expect(page.locator("#bulk-selection [data-select-page]")).to_have_js_property("indeterminate", True)
    expect(page.locator("dialog[open]")).to_have_count(0)
    checks.last.check()
    expect(page.locator("#bulk-selection output b")).to_have_text("2")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#bulk-selection [value=categories]")
    expect(page.locator("#bulk-edit .bulk-row")).to_have_count(2)
    page.fill("#edit-categories input[type=search]", "Strumenti "+group)
    page.click("#edit-categories [data-add-category]")
    assert group in parent_paths(page)
    page.click("#new-category [type=submit]")
    expect(page.locator(".category-checks :checked")).to_have_count(1)
    page.click("#bulk-edit [type=submit]")
    review = page.locator("#bulk-review")
    expect(review).to_be_visible()
    expect(review.locator(".bulk-row")).to_have_count(2)
    expect(review).to_contain_text("Strumenti "+group)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    review.locator("[data-apply]").click()
    expect(page.locator(".flash.ok")).to_contain_text("Articoli aggiornati: 2")
    page.goto("/articles?q=categoria:Strumenti+"+group)
    expect(checks).to_have_count(2)
    page.check("#bulk-selection [data-select-page]")
    page.click("#bulk-selection [value=transfer]")
    rows = page.locator("#bulk-edit .bulk-row")
    expect(rows).to_have_count(2)
    page.fill("#destination-reader [name=destination_code]", "STORE-ORGANIZER-LOCATION:"+uid)
    page.press("#destination-reader [name=destination_code]", "Enter")
    expect(page.locator("#bulk-edit [name=location_id]")).to_have_value(uid)
    rows.first.locator("[name=quantity]").fill("1")
    rows.first.locator("[value=S2]").check()
    expect(rows.first.locator(".bulk-amount output")).to_have_text("2")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#bulk-edit [type=submit]")
    expect(review).to_contain_text("Banco / "+label)
    expect(review).to_contain_text("S2")
    review.locator("[data-dismiss]").click()
    page.click("#bulk-edit [type=submit]")
    review.locator("[data-apply]").click()
    expect(page.locator(".flash.ok")).to_contain_text("Lotti trasferiti: 2. Unità spostate: 4.")
    page.goto("/locations/"+uid)
    expect(page.locator(".place-lot")).to_have_count(2)
    page.goto("/inventory?place="+uid)
    expect(page.locator(".lot-line .bulk-choice")).to_have_count(2)
    page.goto("/articles/"+group+"0")
    expect(page.locator(".batch-card .bulk-choice")).to_have_count(2)
    expect(page.locator(".category-pill")).to_have_count(2)
    # The detail editor shares its parent menu with bulk changes. Searching the
    # checklist must never restrict the parents available to a new category.
    page.click(".category-editor summary")
    editor = page.locator("#edit-categories")
    modal = page.locator("#new-category")
    for root in (group, "Strumenti " + group):
        editor.locator("input[type=search]").fill("Relè")
        editor.locator("[data-add-category]").click()
        paths = parent_paths(page)
        assert group in paths and "Strumenti " + group in paths
        modal.locator("[name=parent_id]").select_option(label=root)
        modal.locator("[type=submit]").click()
        expect(modal).not_to_be_visible()
        expect(editor.get_by_label(root+" / Relè", exact=True)).to_be_checked()
    editor.locator("[data-add-category]").click()
    paths = parent_paths(page)
    assert group+" / Relè" in paths and "Strumenti "+group+" / Relè" in paths
    modal.locator("[data-dismiss]").click()
    editor.locator("[type=submit]").click()
    expect(page.locator(".category-pill")).to_have_count(4)
    page.reload()
    page.click(".category-editor summary")
    editor.locator("[data-add-category]").click()
    paths = parent_paths(page)
    assert group+" / Relè" in paths and "Strumenti "+group+" / Relè" in paths
    modal.locator("[data-dismiss]").click()
    assert not errors, errors
    context.close()
    print(f"Bulk changes and camera button at {width}px OK")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        try:
            for width in (1440, 390):
                exercise(browser, width)
        finally:
            browser.close()
