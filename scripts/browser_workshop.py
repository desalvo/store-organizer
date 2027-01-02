"""Exercise opt-in modules against the disposable stack, without device access."""

import os
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect


def check_plugin_position(p):
    p.goto("/admin/plugins")
    card = p.locator('[data-plugin="work.map"]')
    card.evaluate("el => el.scrollIntoView({block:'center'})")
    p.once("dialog", lambda dialog: dialog.dismiss())
    card.locator('[value="remove"]').click()
    assert p.evaluate("sessionStorage.getItem('storeOrganizerActionPosition')") is None
    for op in ("disable", "enable"):
        p.evaluate("document.fonts.ready")
        top = card.bounding_box()["y"]
        assert p.evaluate("scrollY") > 0
        with p.expect_navigation(wait_until="load"):
            card.locator(f'[value="{op}"]').click()
        expect(card.locator(".flash.ok")).to_be_visible()
        p.evaluate("document.fonts.ready")
        assert abs(card.bounding_box()["y"] - top) <= 3
        assert p.evaluate("sessionStorage.getItem('storeOrganizerActionPosition')") is None


def check(browser, width):
    ctx = browser.new_context(
        base_url="http://127.0.0.1:8000", locale="it-IT", viewport={"width": width, "height": 844}
    )
    p = ctx.new_page()
    p.set_default_timeout(6500)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("/login")
    p.fill("[name=username]", "admin")
    p.fill("[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
    p.click("button[type=submit]")
    expect(p.locator("h1")).to_have_text("Panoramica")
    h = {"X-CSRFToken": p.locator("meta[name=csrf-token]").get_attribute("content")}

    def post(path, **args):
        result = ctx.request.post(path, headers=h, **args)
        assert result.ok or result.status == 302, result.status
        return result

    if width == 390:
        for k in (
            "use",
            "voice",
            "speech",
            "count",
            "spec",
            "semantic",
            "kits",
            "orders",
            "map",
            "lights",
            "loans",
            "invoice",
            "prices",
            "warranty",
            "ar",
            "mapper",
        ):
            assert (
                post("/admin/plugins", form=dict(key="work." + k, op="enable"), max_redirects=0).status
                == 302
            )
    p.goto("/work")
    def tools():
        return p.locator(".tool-tile").evaluate_all("els=>els.map(e=>e.dataset.tool)")
    start=tools()
    assert len(start)==16 and {"ar", "mapper"} <= set(start)
    assert p.evaluate("getComputedStyle(document.body).touchAction")=="manipulation"
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(p.locator(".tool-pic")).to_have_count(len(start))
    if os.environ.get("TOOLS_SCREEN"):
        p.locator(".tool-grid").screenshot(path=os.environ["TOOLS_SCREEN"]+str(width)+".jpg")
    first=p.locator(".tool-grip").first
    with p.expect_response("**/api/work/order") as order:
        first.drag_to(p.locator(".tool-tile").nth(1))
    assert order.value.ok
    expect(p.locator("#order-status")).to_have_text("Ordine salvato")
    changed=[start[1],start[0],*start[2:]]
    p.reload()
    assert tools()==changed
    with p.expect_response("**/api/work/order") as order:
        first.press("ArrowRight")
    assert order.value.ok
    expect(p.locator(".tool-grid")).not_to_have_attribute("aria-busy","true")
    assert tools()==start
    with p.expect_response("**/api/work/order") as order:
        first.press("End")
    assert order.value.ok
    expect(p.locator("#default-order")).to_be_enabled()
    with p.expect_response("**/api/work/order") as order:
        p.click("#default-order")
    assert order.value.ok and tools()==start
    check_plugin_position(p)
    uid = uuid4().hex[:8].upper()
    place = post("/api/locations", form=dict(name="A3 " + uid, position="Laboratorio")).json()["uid"]
    code = "RL" + uid
    post(
        "/api/articles/manual",
        data=dict(
            name="Relè 12 V DC · 10 A",
            barcode=code,
            quantity=3,
            serial_numbers="S02\nS03" + uid,
            location_id=place,
            category="Elettromeccanica",
        ),
    )

    def fits():
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), p.url
        assert not errors, errors

    p.goto("/articles")
    # A full-width shortcut used to wrap below the field over "Select page".
    for test_width in (320, 390, 440, 760, 761, 1024, 1440, width):
        p.set_viewport_size({"width": test_width, "height": 844})
        search = p.locator("#search").bounding_box()
        shortcut = p.locator(".voice-link").bounding_box()
        query = p.locator("#query").bounding_box()
        bar = p.locator("#bulk-selection").bounding_box()
        assert 36 <= shortcut["width"] <= 44, (test_width, shortcut)
        assert query["x"] + query["width"] <= shortcut["x"]
        assert shortcut["x"] + shortcut["width"] <= search["x"] + search["width"]
        assert shortcut["y"] >= search["y"]
        assert shortcut["y"] + shortcut["height"] <= search["y"] + search["height"] <= bar["y"]
        fits()
    p.click(".voice-link")
    p.fill("[name=q]", "Dove sono i relè da 12 volt?")
    p.click("button[value=search]")
    expect(p.locator(".answer").first).to_be_visible()
    fits()
    for path in [
        "",
        "/map",
        "/lights",
        "/invoice",
        "/prices",
        "/orders",
        "/loans",
        "/kits",
        "/warranty",
        "/spec",
        "/semantic",
        "/speech",
    ]:
        assert p.goto("/work" + path + "?code=" + code).ok
        fits()
    p.close()
    p=ctx.new_page()
    p.set_default_timeout(6500)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("/work/use")
    assert not p.locator("select[name=code]").count()
    p.fill("[data-pick=article]",code)
    p.click(".picker .matches button")
    p.locator("[data-new]").first.evaluate("n=>n.open=true")
    p.check("[name=new_contact]")
    p.fill("[name=contact_reference]", "Lab-"+uid)
    p.fill("[name=owner]", "Banco")
    p.check("[name=serial][value=S02]")
    p.click("[value=assign]")
    expect(p.locator("#work-review")).to_be_visible()
    p.click("[data-cancel]")
    p.click("[value=assign]")
    p.click("[data-commit]")
    expect(p.locator(".flash.ok")).to_be_visible()
    fits()
    p.goto("/articles/" + code)
    expect(p.locator(".detail-hero")).to_contain_text("Banco")
    p.goto("/work/contacts/")
    p.fill("[data-pick=contact]", "Lab-"+uid)
    p.click(".picker .matches button")
    expect(p.locator("[name=contact_reference]")).to_have_value("Lab-"+uid)
    fits()
    p.goto("/work/loans?code="+code)
    p.fill("[name=owner]", "Lab-"+uid)
    p.click(".picker .matches button")
    expect(p.locator("[name=owner]")).to_have_value("Banco")
    fits()
    p.close()
    p=ctx.new_page()
    p.set_default_timeout(6500)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("/work/count")
    expect(p.locator("[data-scanner] .photo-input").first).to_have_css("opacity", "0")
    with p.expect_file_chooser() as chooser:
        p.locator("[data-scanner] .button-link").first.click()
    assert chooser.value.element.get_attribute("capture") == "environment"
    p.fill("[name=scan]", "STORE-ORGANIZER-LOCATION:" + place)
    p.press("[name=scan]", "Enter")
    expect(p.locator(".workshop select[name=location]")).to_have_value(place)
    p.click("button[value=start]")
    p.fill("[name=scan]", "S03" + uid)
    p.press("[name=scan]", "Enter")
    expect(p.locator("[data-expected]")).to_have_value("1")
    fits()
    p.click("[value=save]")
    expect(p.locator("[data-expected]")).to_have_value("1")
    p.fill("[name=scan]", "S03" + uid)
    p.press("[name=scan]", "Enter")
    expect(p.locator("[data-scanner] output")).to_contain_text("Seriale già letto")
    expect(p.locator("[data-expected]")).to_have_value("1")
    assert not errors, errors
    print("Workshop modules OK", width)
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        for width in (390, 1440):
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
            try:
                check(browser, width)
            finally:
                browser.close()
