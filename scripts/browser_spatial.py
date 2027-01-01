"""Exercise browser QR detection with generated shelf labels and a synthetic camera."""

import base64
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect


def run(browser, width, engine):
    ctx = browser.new_context(
        base_url="http://127.0.0.1:8000",
        locale="it-IT",
        viewport={"width": width, "height": 844},
        is_mobile=width < 600,
        has_touch=width < 600,
    )
    p = ctx.new_page()
    p.set_default_timeout(10000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.goto("/login")
    p.fill("[name=username]", "admin")
    p.fill("[name=password]", os.environ["ADMIN_INITIAL_PASSWORD"])
    p.click("button[type=submit]")
    expect(p.locator("h1")).to_have_text("Panoramica")
    h = {"X-CSRFToken": p.locator("meta[name=csrf-token]").get_attribute("content")}

    def post(path, **args):
        r = ctx.request.post(path, headers=h, **args)
        assert r.ok or r.status == 302, (r.status, path)
        return r

    def fits():
        assert not errors, errors
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), p.url

    if width == 390:
        for plugin in ("ar", "mapper", "geometry"):
            post("/admin/plugins", form=dict(key="work." + plugin, op="enable"), max_redirects=0)
    key = uuid4().hex[:8].upper()
    uids = [
        post("/api/locations", form=dict(name=k + key, position="Lab")).json()["uid"]
        for k in ("Nord ", "Sud ")
    ]
    code = "OPT" + key
    post(
        "/api/articles/manual",
        data=dict(name="Modulo ottico", barcode=code, quantity=3, category="Rete", location_id=uids[0]),
    )
    p.goto("/work/ar")
    p.select_option("#where", uids[0])
    expect(p.locator("#contents")).to_contain_text(code)
    p.fill("#work-search input", code)
    p.click("#work-search button[value=search]")
    expect(p.locator("#results button")).to_have_count(1)
    fits()
    # Use the actual SVG labels in a single photo. No synthetic decode result.
    png = p.evaluate(
        """async ids=>{
      const c=document.createElement('canvas'),g=c.getContext('2d');
      c.width=760;c.height=380;g.fillStyle='white';g.fillRect(0,0,760,380);
      for(const [i,uid] of ids.entries()){
        const img=new Image();img.src='/locations/'+uid+'/qr.svg';await img.decode();
        g.drawImage(img,380*i,0,380,380);
      }
      window.testCanvas=c;
      return c.toDataURL().split(',')[1];
    }""",
        uids,
    )
    if engine == "chromium":
        p.evaluate("""()=>{
          const camera=testCanvas.captureStream(10);
          Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>camera});
          window.cameraTrack=camera.getVideoTracks()[0];
          window.BarcodeDetector=undefined;
          setInterval(()=>{testCanvas.getContext('2d').fillRect(0,0,1,1);},120);
        }""")
        p.click("#start")
        expect(p.locator("#markers button")).to_have_count(2)
        p.click("#stop")
        assert p.evaluate("cameraTrack.readyState==='ended'")
    p.set_input_files(
        "#photo", dict(name="labels.png", mimeType="image/png", buffer=base64.b64decode(png))
    )
    expect(p.locator("#markers button")).to_have_count(2)
    expect(p.locator("#markers .found")).to_have_count(1)
    expect(p.locator("#contents")).to_contain_text(code)
    fits()
    p.click("#capture")
    p.wait_for_url("**/work/mapper?capture=1")
    p.wait_for_selector("#revision:not(:empty)")
    for i, (name, alt) in enumerate([("Lab", -3), ("Studio", 0)]):
        p.locator("#rooms").evaluate("el=>el.open=true")
        p.click("#new-room")
        for field, value in dict(
            building=key, floor=str(i - 1), elevation=str(alt), title=name, x="0", z="0"
        ).items():
            p.fill("#room-form [name=" + field + "]", value)
        with p.expect_response("**/api/spatial/v1/preview") as preview:
            p.click("#apply-room")
        assert preview.value.ok
        expect(p.locator("#building")).to_have_value(key)
        expect(p.locator("#floor")).to_have_value(str(i - 1))
        expect(p.locator("#room option:checked")).to_have_text(name)
        fits()
    p.select_option("#floor", "-1")
    p.select_option("#mode", "building")
    expect(p.locator("#room option:checked")).to_have_text("Lab")
    p.locator("#racks").evaluate("el=>el.open=true")
    p.fill("#shelf-form [name=title]", "Cavi")
    p.click("#shelf-form button:not([type])")
    expect(p.locator("#front option")).to_have_count(1)
    expect(p.locator("#estimates p")).to_have_count(2)
    p.click("#estimate")
    expect(p.locator("#pins button")).to_have_count(2)
    p.once("dialog", lambda d: d.dismiss())
    p.click("#save-map")
    expect(p.locator("#save-map")).to_be_enabled()
    p.once("dialog", lambda d: d.accept())
    p.click("#save-map")
    expect(p.locator("#edit-status")).to_contain_text("Salvato")
    p.goto("/work/mapper?ref=" + uids[0])
    expect(p.locator("#contents")).to_contain_text(code)
    expect(p.locator("#pins button")).to_have_count(2)
    for mode in ("plan", "floor", "walk", "orbit", "building"):
        p.select_option("#mode", mode)
        p.locator("#world").press("ArrowUp")
        fits()
    p.locator("#exchange").evaluate("el=>el.open=true")
    with p.expect_download() as downloaded:
        p.click("#glb")
    assert downloaded.value.path().read_bytes().startswith(b"glTF")
    for w in (320, 390, 760, 1024, 1440):
        p.set_viewport_size(dict(width=w, height=844))
        fits()
    print(engine, width, "QR / AR / floors / GLB OK")
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        engine = os.getenv("SPATIAL_BROWSER", "chromium")
        app = getattr(pw, engine)
        browser = app.launch(
            executable_path=os.getenv("CHROMIUM_BIN") if engine == "chromium" else app.executable_path
        )
        try:
            for width in (390, 1440):
                run(browser, width, engine)
        finally:
            browser.close()
