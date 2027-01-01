"""Exercise a disposable, loopback-only CI instance on desktop and phone layouts."""
import base64
import os
import re
import uuid

from playwright.sync_api import expect, sync_playwright


def exercise(browser, width, height):
    context = browser.new_context(locale="it-IT", base_url="http://127.0.0.1:8000", viewport={"width": width, "height": height})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("/login")
    page.fill("input[name=username]", "admin")
    page.fill("input[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
    page.click("button[type=submit]")
    expect(page.locator("h1")).to_have_text("Panoramica")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    nav = "#sidebar" if width >= 900 else ".phone-tabs"
    page.locator(nav+' a[href="/articles"]').click()
    expect(page.locator("h1")).to_have_text("Magazzino")
    expect(page.locator(".drawer")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.locator(".phone-bar" if width < 900 else "#sidebar")).to_be_visible()
    token = page.locator("meta[name=csrf-token]").get_attribute("content")
    page.goto("/admin/vision")
    expect(page.locator("button[value=install]")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.select_option("#vision-profile", "claude")
    page.wait_for_url("**/admin/vision?profile=claude")
    expect(page.locator("input[name=key]")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("/articles")
    code = "T" + uuid.uuid4().hex[:12]
    name = f"Prova {width}"
    response = context.request.post("/api/articles/manual", headers={"X-CSRFToken": token},
                                    data={"barcode": code, "name": name, "quantity": 3, "category": str(width)})
    assert response.ok, response.status
    page.goto("/articles/new")
    page.fill("#barcode", code)
    page.press("#barcode", "Enter")
    expect(page.locator("#result .article-name")).to_have_text(name)
    page.goto("/articles")
    page.fill("#query", code)
    page.press("#query", "Enter")
    inventory = page.locator(".stock-item").filter(has_text=name)
    expect(inventory).to_have_count(1)
    inventory.click()
    expect(page.locator(".sheet[open] .stock-summary")).to_contain_text("3 pz")
    quick = page.locator(".sheet[open] .quick-quantity")
    quick.locator("button[title='Aumenta di 1']").click()
    expect(quick.locator("output")).to_have_text("4")
    quick.locator("button[title='Diminuisci di 1']").click()
    expect(quick.locator("output")).to_have_text("3")
    page.keyboard.press("Escape")
    if width < 600:
        page.get_by_role("button", name="Filtri").click()
        page.get_by_role("link", name="Mostra griglia").click()
        expect(page.locator(".stock-grid")).to_be_visible()
        page.get_by_role("button", name="Filtri").click()
        page.get_by_role("link", name="Mostra elenco").click()
    else:
        page.get_by_role("link", name="Griglia", exact=True).click()
        expect(page.locator(".stock-grid")).to_be_visible()
        page.get_by_role("link", name="Elenco", exact=True).click()
    expect(page.locator(".stock-list .stock-item")).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Filtri").click()
    expect(page.locator("#filter-panel")).to_be_visible()
    page.keyboard.press("Escape")
    page.locator("#management > summary").click()
    group = page.locator("details.category-group").filter(has_text=name)
    group.locator("summary").click()
    if width > 1000:
        for size in (320, 390, 768, 1024, 1280, 1440, 1920):
            page.set_viewport_size({"width": size, "height": height})
            assert group.evaluate("""group => {
                const table = group.querySelector('.table-wrap');
                return table.scrollWidth <= table.clientWidth + 1 &&
                    [...table.querySelectorAll('td')].every(cell => cell.clientWidth >= 90) &&
                    [...table.querySelectorAll('.icon-action')].every(button =>
                        button.clientWidth >= 40 && button.getAttribute('aria-label'));
            }"""), size
        page.set_viewport_size({"width": width, "height": height})
        # Do not let a queued resize or scroll event dismiss the keyboard tooltip.
        save = group.get_by_role("button", name="Salva", exact=True)
        save.scroll_into_view_if_needed()
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        save.focus()
        expect(page.get_by_role("tooltip")).to_contain_text("giacenza")
        page.keyboard.press("Escape")
        expect(page.get_by_role("tooltip")).to_be_hidden()
    group.locator("input[name=quantity]").fill("7")
    group.get_by_role("button", name="Salva", exact=True).click()
    expect(group.locator(".batch-summary-cell strong")).to_have_text("Totale: 7")
    assert page.evaluate("location.hash") == ""
    expect(group.locator("input[name=quantity]")).to_be_in_viewport()
    assert group.get_attribute("open") is not None
    with page.expect_event("dialog") as prompt:
        page.once("dialog", lambda dialog: dialog.dismiss())
        group.locator(".batch-actions-vertical button.danger").click()
    assert prompt.value.type == "confirm"
    group.locator(".article-title-link").click()
    expect(page).to_have_url("http://127.0.0.1:8000/articles/" + code)
    page.fill("#new-batch [name=batch_code]", "LOT-" + code)
    page.click("#new-batch [data-add-location]")
    page.fill("#new-location [name=name]", "Ripiano " + code)
    page.fill("#new-location [name=position]", "Deposito")
    page.click("#new-location [type=submit]")
    expect(page.locator("#new-location")).to_be_hidden()
    expect(page.locator("#new-batch option:checked")).to_contain_text(code)
    expect(page.locator("#new-batch [name=batch_code]")).to_have_value("LOT-" + code)
    page.fill("#new-batch [name=purchase_url]", "https://documents.invalid/orders/" + code)
    page.click("#new-batch [type=submit]")
    page.get_by_role("link", name="Deposito / Ripiano " + code).click()
    expect(page.locator(".place-lot")).to_contain_text("LOT-" + code)
    expect(page.locator("#place-label img")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with page.expect_download() as exported:
        page.click("#place-label [download]")
    assert exported.value.suggested_filename.endswith(".svg")
    page.emulate_media(media="print")
    expect(page.locator("#place-label img")).to_be_visible()
    expect(page.locator(".place-lot")).to_be_hidden()
    page.emulate_media(media="screen")
    place_url = page.url
    page.get_by_role("link", name="Esporta etichetta").click()
    expect(page.locator("#proof-img")).to_be_visible()
    expect(page.locator("#proof-img")).to_have_js_property("naturalWidth", 1200)
    expect(page.locator("#proof-img")).to_have_js_property("naturalHeight", 720)
    expect(page.locator("#print-size")).to_contain_text("1200 × 720 px · 609 dpi")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with page.expect_download() as label:
        page.click('[data-export="png"]')
    assert label.value.suggested_filename.endswith("b3s-50x30mm.png")
    page.click("#more")
    expect(page.locator("#print-count")).to_have_text("2 etichette")
    page.click("#less")
    page.check('#symbol-options input[value="dm"]')
    expect(page.locator("#print-size")).to_contain_text("Data Matrix")
    page.check('#symbol-options input[value="qr"]')
    page.click("#pick-label")
    page.fill("#print-search input", code)
    page.locator("#pick-results button").filter(has_text=name).click()
    page.click("#print-picker [data-dismiss]")
    expect(page.locator("#print-count")).to_have_text("2 etichette")
    page.select_option("#print-options [name=printer]", "brother")
    expect(page.locator("#print-size")).to_contain_text("29 × 90 mm")
    with page.expect_download() as labels:
        page.click('[data-export="pdf"]')
    assert labels.value.suggested_filename.endswith("brother-29x90mm.pdf")
    page.select_option("#print-options [name=printer]", "zebra")
    page.fill("#print-options [name=width]", "76.2")
    expect(page.locator("#print-size")).to_contain_text("76.2 × 30 mm")
    with page.expect_download() as zpl:
        page.click('[data-export="zpl"]')
    assert zpl.value.suggested_filename.endswith(".zpl")
    page.reload()
    expect(page.locator("#print-options [name=width]")).to_have_value("76.2")
    expect(page.locator("#print-count")).to_have_text("1 etichetta")
    page.goto("/reader")
    page.fill("#reader [name=code]", place_url)
    page.press("#reader [name=code]", "Enter")
    expect(page).to_have_url(place_url)
    page.goto("/reader")
    page.check("#reader-tab")
    page.fill("#reader [name=code]", code)
    page.press("#reader [name=code]", "Tab")
    expect(page).to_have_url("http://127.0.0.1:8000/articles/" + code)
    page.goto("/inventory?q=" + code)
    expect(page.locator(".qty-total")).to_have_text("8")
    page.locator(".lot-line a").first.click()
    page.click("#transfer summary")
    page.fill("#transfer [name=destination_code]", place_url)
    page.press("#transfer [name=destination_code]", "Enter")
    expect(page.locator("#transfer option:checked")).to_have_text("Deposito / Ripiano " + code)
    expect(page.locator("#transfer [name=available]")).to_have_value("7")
    page.fill("#transfer [name=quantity]", "2")
    page.select_option("#transfer [name=location_id]", label="Deposito / Ripiano " + code)
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#transfer button[type=submit]")
    expect(page.locator("#transfer [name=available]")).to_have_value("2")
    page.goto("/inventory?q=" + code)
    expect(page.locator(".qty-total")).to_have_text("8")
    expect(page.locator(".lot-line")).to_have_count(3)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("/locations")
    page.fill("#place-search", code)
    expect(page.locator(".place-card:visible")).to_have_count(1)
    page.goto("/articles")
    page.locator('[data-open="scan"]').click()
    expect(page.locator("#scan")).to_be_visible()
    assert page.locator("#scan").evaluate("el => el.scrollWidth <= el.clientWidth")
    # Render a known product label in Chromium with no outside image requests.
    encoded = page.evaluate("""() => {
      const c = document.createElement('canvas');
      c.width = 1200; c.height = 350;
      const ctx = c.getContext('2d');
      ctx.fillStyle = 'white'; ctx.fillRect(0, 0, c.width, c.height);
      ctx.fillStyle = 'black'; ctx.font = '56px sans-serif';
      ctx.fillText('Product: Gigabit Switch', 40, 100);
      ctx.fillText('Brand: ACME', 40, 190);
      ctx.fillText('SKU: LAB-457', 40, 280);
      return c.toDataURL('image/png').split(',')[1];
    }""")
    photo = {"name": "label.png", "mimeType": "image/png", "buffer": base64.b64decode(encoded)}
    page.set_input_files("#pick-photo", [photo, photo])
    for _ in range(2):
        page.click("#studio-keep")
    expect(page.locator("#photo-count")).to_have_text("2 / 4")
    page.get_by_role("button", name="Ruota foto 2 di 90 gradi").click()
    # The browser decodes and re-encodes the source before replacing the thumbnail.
    expect(page.locator("#analyze")).to_be_enabled(timeout=15000)
    expect(page.locator("#photo-status")).not_to_contain_text("Rotazione non riuscita")
    expect(page.locator("#photo-list img").last).to_have_js_property("naturalWidth", 350, timeout=15000)
    page.click("#analyze")
    expect(page.locator("#photo-review")).to_be_visible(timeout=30000)
    expect(page.locator("#label-save input[name=name]")).to_have_value("Gigabit Switch")
    page.get_by_role("button", name="Confronta foto 2").click()
    expect(page.locator("#zoom-frame img")).to_have_js_property("naturalWidth", 350)
    page.click("#zoom-size")
    expect(page.locator("#zoom-frame")).to_have_class("expanded")
    page.keyboard.press("Escape")
    expect(page.locator("#label-zoom")).to_be_hidden()
    expect(page.locator("#zoom-frame img")).not_to_have_attribute("src", re.compile(".+"))
    expect(page.locator("#label-save input[name=name]")).to_have_value("Gigabit Switch")
    page.fill("#label-save input[name=barcode]", code + "A")
    page.fill("#label-save input[name=name]", "Etichetta " + str(width))
    page.select_option("#photo-cover", "0")
    page.click("#label-save button[type=submit]")
    expect(page).to_have_url("http://127.0.0.1:8000/articles/" + code + "A", timeout=10000)
    expect(page.locator("img[src*='/uploads/article-images/']").first).to_be_visible()
    # Change the product cover only after preview AND save. The camera and gallery share this flow.
    encoded = page.evaluate("""() => {
      const c = document.createElement('canvas');
      c.width = 840; c.height = 600;
      const ctx = c.getContext('2d');
      ctx.fillStyle = '#eceadf'; ctx.fillRect(0,0,840,600);
      ctx.fillStyle = '#115441'; ctx.fillRect(215,170,410,260);
      ctx.fillStyle = '#dd8533'; ctx.fillRect(270,225,230,110);
      return c.toDataURL('image/png').split(',')[1];
    }""")
    product = {"name": "part.png", "mimeType": "image/png", "buffer": base64.b64decode(encoded)}
    # The native close event is queued. Reopening in the same frame used to cancel the new preview.
    page.evaluate("""() => {
      const field = document.querySelector('#edit-article input[capture]');
      const image = document.createElement('canvas');
      image.width = image.height = 96;
      const ctx = image.getContext('2d');
      ctx.fillStyle = 'white'; ctx.fillRect(0,0,96,96);
      const raw = atob(image.toDataURL('image/png').split(',')[1]);
      for (let i=0; i<3; i++) {
        const transfer = new DataTransfer();
        transfer.items.add(new File([Uint8Array.from(raw, c => c.charCodeAt(0))], 'part.png', {type: 'image/png'}));
        field.files = transfer.files;
        field.dispatchEvent(new Event('change'));
        if (i<2) document.getElementById('studio-cancel').click();
      }
      // Simulate a delayed event from the previous selection even on browsers that coalesce it.
      document.getElementById('product-studio').dispatchEvent(new Event('close'));
    }""")
    expect(page.locator("#studio-use")).to_be_enabled(timeout=15000)
    page.click("#studio-use")
    expect(page.locator("#product-studio")).to_be_hidden(timeout=5000)
    expect(page.locator("#edit-article [data-photo-picker] img")).to_be_visible()
    page.locator("#edit-article [data-photo-picker] button").click()
    edit = page.locator("#edit-article")
    edit.locator("input[capture]").set_input_files(product)
    expect(page.locator("#studio-status")).to_contain_text("Prodotto isolato")
    assert page.locator("#product-studio").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.click("#studio-cancel")
    expect(edit.locator("[data-photo-picker] img")).to_be_hidden()
    edit.locator("input[type=file]:not([capture])").set_input_files(photo)
    page.set_input_files("#studio-replace", product)
    expect(page.locator("#studio-status")).to_contain_text("Prodotto isolato")
    page.uncheck("#studio-cut")
    expect(page.locator("#studio-status")).to_contain_text("Inquadratura intera")
    expect(page.locator("#studio-result")).to_have_js_property("naturalWidth", 840)
    page.uncheck("#studio-enhance")
    expect(page.locator("#studio-status")).to_contain_text("Colori originali")
    page.locator("#studio-original").click()
    expect(page.locator("#studio-status")).to_contain_text("Prodotto isolato")
    page.click("#studio-use")
    expect(edit.locator("[data-photo-picker] img")).to_be_visible()
    saved = page.locator("img[src*='/uploads/article-images/']").first
    expect(saved).to_have_js_property("naturalWidth", 1200)
    edit.locator("button[type=submit]").click()
    expect(page.locator(".flash").first).to_contain_text("aggiornati")
    expect(saved).to_be_visible()
    assert saved.evaluate("el => el.naturalWidth > 390 && el.naturalWidth < 520")
    source = saved.get_attribute("src")
    saved.click()
    expect(page.locator("#image-modal")).to_be_visible()
    page.click("#picture-plus")
    expect(page.locator("#image-modal-img")).to_have_class("magnified")
    page.click("#picture-fit")
    page.keyboard.press("Escape")
    expect(page.locator("#image-modal")).to_be_hidden()
    page.click("#edit-current-photo")
    page.check("#studio-flatten")
    expect(page.locator("#studio-status")).to_contain_text("Prospettiva corretta")
    expect(page.locator("#studio-cut")).to_be_disabled()
    corner = page.locator("#studio-corners button").first
    before = corner.get_attribute("style")
    corner.press("ArrowRight")
    expect(page.locator("#studio-use")).to_be_enabled()
    assert corner.get_attribute("style") != before
    page.click("#studio-use")
    expect(edit.locator("[data-photo-picker] img")).to_be_visible()
    edit.locator("[data-photo-picker] button").click()
    expect(saved).to_have_attribute("src", source)
    # Re-read a known label. The separate stock action must leave the saved name and JPEG intact.
    page.goto("/articles/new")
    existing = page.evaluate("""() => {
      const c = document.createElement('canvas');
      c.width = 1200; c.height = 350;
      const ctx = c.getContext('2d');
      ctx.fillStyle = 'white'; ctx.fillRect(0, 0, c.width, c.height);
      ctx.fillStyle = 'black'; ctx.font = '56px sans-serif';
      ctx.fillText('SKU: LAB-457', 40, 100);
      ctx.fillText('LOT: B314', 40, 200);
      return c.toDataURL('image/png').split(',')[1];
    }""")
    if width == 1440:
        response = context.request.post("/api/articles/manual", headers={"X-CSRFToken": token},
                                        data={"barcode": "LAB457", "name": "Prodotto locale", "quantity": 0})
        assert response.ok
    page.set_input_files("#pick-photo", {"name": "lot.png", "mimeType": "image/png",
                                          "buffer": base64.b64decode(existing)})
    page.click("#studio-keep")
    page.click("#analyze")
    expect(page.locator("#add-label-batch")).to_be_visible(timeout=30000)
    expect(page.locator("#create-label")).to_be_hidden()
    expect(page.locator("#label-match")).to_contain_text("Prodotto locale")
    page.fill("#label-save input[name=quantity]", "2")
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.click("#add-label-batch")
    expect(page.locator("#add-label-batch")).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#add-label-batch")
    expect(page).to_have_url("http://127.0.0.1:8000/articles/LAB457")
    expect(page.locator("body")).to_contain_text("Prodotto locale")
    # Exercise navigation, stock changes and both confirmation outcomes on disposable data.
    def post(path, **values):
        answer = context.request.post(path, headers={"X-CSRFToken": token}, data=values)
        assert answer.ok, answer.status
        return answer.json()

    sample = code + "CAT"
    parent = post("/api/categories", name="Radice " + code)["category_id"]
    child = post("/api/categories", name="Unità " + code, parent_id=parent)["category_id"]
    post("/api/articles/manual", barcode=sample, name="Oggetto " + sample, brand="Acme" + code, quantity=0,
         item_barcode="000" + sample, pn_barcode="PN-" + sample)
    page.goto("/articles/" + sample)
    page.fill("#stock-editor [name=quantity]", "2")
    page.fill("#stock-editor [name=serial_numbers]", "P-1\nP-2")
    page.click("#stock-editor [data-add-location]")
    page.fill("#new-location [name=name]", "Iniziale " + code)
    page.fill("#new-location [name=position]", "Deposito")
    page.click("#new-location [type=submit]")
    expect(page.locator("#new-location")).to_be_hidden()
    page.click("#stock-editor button[type=submit]")
    expect(page.locator("#batches .lot-place")).to_contain_text("Deposito / Iniziale " + code)
    page.reload()
    expect(page.locator("#batches .lot-place")).to_contain_text("Deposito / Iniziale " + code)
    page.goto("/reader?mode=dispatch")
    page.fill("#reader [name=code]", "PN-" + sample)
    page.press("#reader [name=code]", "Enter")
    expect(page.locator("[data-dispatch]")).to_be_disabled()
    page.check('#dispatch [value="P-1"]')
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.click("[data-dispatch]")
    expect(page.locator('#dispatch [value="P-1"]')).to_be_checked()
    post("/api/articles/" + sample + "/categories", category_ids=[child])
    page.goto("/articles")
    if width < 900:
        page.click("#nav-toggle")
    page.locator('#sidebar .side-categories summary').click()
    rail = page.locator("#sidebar [data-category-nav]")
    expect(rail.get_by_text("Unità " + code)).to_have_count(0)
    rail.get_by_role("button", name="Espandi Radice " + code).click()
    expect(rail.get_by_text("Unità " + code)).to_be_visible()
    rail.get_by_role("searchbox").fill("unita " + code)
    expect(rail.locator(".category-hits")).to_contain_text("Radice " + code + " / Unità")
    rail.get_by_role("searchbox").press("Enter")
    expect(page.locator(".stock-item")).to_have_count(1)
    if width < 600:
        page.get_by_role("button", name="Filtri").click()
    page.locator("[data-open=category-picker]:visible").click()
    page.locator("#category-picker input").fill("unita " + code)
    expect(page.locator("#category-picker .category-hits a")).to_have_count(1)
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    page.goto("/operators/producers")
    page.fill("#producer-search", "acme" + code)
    expect(page.locator("[data-producer]:visible")).to_have_count(1)
    page.locator(".producer-link:visible").click()
    expect(page.locator(".stock-item")).to_have_count(1)
    page.locator(".stock-item").click()
    page.locator(".sheet[open] [href$='#stock-editor']").click()
    expect(page.locator("#stock-editor .delete-article")).to_be_disabled()
    page.click("#stock-editor .serial-out summary")
    page.check('#stock-editor .serial-out [value="P-1"]')
    expect(page.locator("#stock-editor output")).to_have_text("1")
    page.check('#stock-editor .serial-out [value="P-2"]')
    expect(page.locator("#stock-editor output")).to_have_text("0")
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#stock-editor button[type=submit]")
    button = page.locator("#stock-editor .delete-article")
    expect(button).to_be_enabled()
    page.once("dialog", lambda dialog: dialog.dismiss())
    button.click()
    expect(button).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    button.click()
    expect(page.locator("h1")).to_have_text("Magazzino")
    expect(page.locator(".stock-item").filter(has_text=sample)).to_have_count(0)
    for path in ("/statistics","/documents","/admin/backups","/admin/audit","/admin/plugins"):
        page.goto(path)
        expect(page.locator("h1")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
        if path=="/statistics":
            expect(page.locator(".chart svg").first).to_be_visible()
            page.fill("[name=barcode]", sample)
            page.click("button:has-text('Applica')")
            expect(page.get_by_text("eliminazione", exact=True)).to_be_visible()
        if path=="/admin/plugins":
            expect(page.locator("[data-plugin=riordino]")).to_be_visible()
    page.goto("/operators/producers")
    page.route("**/api/brands/web",lambda route: route.fulfill(json={
        "data":{"website_url":"https://company.invalid","phone":"112","description":"Strumenti"},
        "preview":""}))
    company = page.locator("form:has(.company-web)")
    company.locator("[name=name]").fill("Demo")
    company.locator("[name=phone]").fill("111")
    company.locator("[name=website_url]").fill("https://company.invalid")
    company.locator("[data-read-company]").click()
    company.locator("[data-fill-company]").click()
    expect(company.locator("[name=phone]")).to_have_value("111")
    expect(company.locator("[name=description]")).to_have_value("Strumenti")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("/articles/new")
    shared = "https://shop.invalid/switch"
    page.route("**/api/product-link",lambda route: route.fulfill(json={"article":{
        "barcode":"N-"+code, "name":"Dispositivo", "price":"30.50", "currency":"USD",
        "shared_url":shared, "final_url":shared,"observed":"2026-12-31","offer":{"Venditore":"Lab"},
        "ids":{"MPN":"N-"+code},"photos":[]}}))
    page.fill("#amazon-share",shared)
    page.click("#read-share")
    draft = page.locator("#result #manual-article-form")
    expect(draft.locator("[name=price]")).to_have_value("30.50")
    expect(draft.locator("[name=currency]")).to_have_value("USD")
    expect(draft.locator("[name=purchase_unit_price]")).to_have_value("")
    expect(draft.locator("[name=location_id]")).to_be_visible()
    draft.locator("[name=item_barcode]").fill("00009")
    draft.locator("[name=pn_barcode]").fill("R-17")
    draft.locator("[data-add-category]").click()
    page.fill("#new-category [name=name]", "In linea " + code)
    page.click("#new-category [type=submit]")
    expect(page.locator("#new-category")).to_be_hidden()
    expect(draft.locator("[name=category]")).to_have_value("In linea " + code)
    expect(draft.locator("[name=price]")).to_have_value("30.50")
    expect(draft.locator("[name=item_barcode]")).to_have_value("00009")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("/articles/"+code)
    page.locator(".category-editor summary").click()
    editor = page.locator("#edit-categories")
    old = editor.locator("input[type=checkbox]:checked")
    expect(old).to_have_count(1)
    parent = old.input_value()
    old.uncheck()
    editor.locator("input[type=search]").fill("Schede")
    editor.locator("[data-add-category]").click()
    page.select_option("#new-category [name=parent_id]", parent)
    page.click("#new-category [type=submit]")
    expect(page.locator("#new-category")).to_be_hidden()
    expect(editor.locator("input:checked")).to_have_count(1)
    editor.locator("[type=submit]").click()
    expect(page.locator(".category-pill").first).to_have_text(str(width)+" / Schede")
    page.goto("/")
    for language, title in [("de","Übersicht"),("fr","Vue d’ensemble"),("en","Overview"),("default","Panoramica")]:
        if width < 900:
            page.locator("#nav-toggle").click()
        page.select_option("#ui-choice",language)
        expect(page.locator("h1")).to_have_text(title)
        expect(page.locator("html")).to_have_attribute("lang", "it" if language == "default" else language)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("/admin/import/inventree")
    expect(page.locator("#import-confirm")).to_be_hidden()
    expect(page.locator("#import-mode")).to_have_value("fill")
    page.locator('[data-open="profile"]:visible').first.click()
    page.get_by_role("button", name="Logout").click()
    expect(page.locator("h1")).to_have_text("Accesso")
    assert not errors, errors
    context.close()
    print(f"Chromium {width}x{height} OK")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        try:
            exercise(browser, 1440, 900)
            exercise(browser, 390, 844)
        finally:
            browser.close()
