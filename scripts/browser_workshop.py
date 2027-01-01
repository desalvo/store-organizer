"""Exercise opt-in modules against the disposable stack, without device access."""

import os
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect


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
        ):
            assert (
                post("/admin/plugins", form=dict(key="work." + k, op="enable"), max_redirects=0).status
                == 302
            )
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
    p.goto("/work/use?code=" + code)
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
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
        try:
            for width in (390, 1440):
                check(browser, width)
        finally:
            browser.close()
