"""Exercise browser QR detection with generated shelf labels and a synthetic camera."""

import base64
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect


def run(browser, width, engine):
    ctx = browser.new_context(
        base_url="http://127.0.0.1:8000",
        locale="it-IT",
        user_agent="Mobile StoreOrganizerMobile/1" if width == 390 else None,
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
    p.goto("/reader")
    if width == 390:
        expect(p.locator("#device-scan")).to_be_visible()
        p.select_option("[name=mode]", "intake")
        p.evaluate("value=>window.storeScan(value)", code)
        expect(p.locator("#reader [name=code]")).to_have_value(code)
        assert not p.locator("#reader-result").inner_text()
    else:
        expect(p.locator("#device-scan")).to_be_hidden()
    fits()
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
    if width == 390:
        expect(p.locator("#device-room")).to_be_visible()
        p.once("dialog", lambda d: d.accept())
        p.evaluate("window.storeRoom([7.1234,3.8,2.4])")
        expect(p.locator("#room-form [name=width]")).to_have_value("7.123")
        expect(p.locator("#save-map")).to_be_disabled()
        p.evaluate("window.storeRoom([-1,1,1])")
        expect(p.locator("#room-form [name=width]")).to_have_value("7.123")
        p.locator("#stereo").evaluate("el=>el.open=true")
        fits()
        # True horizontal disparity of 16 px. Data goes through canvas conversion and the pod worker.
        for side, shift in [("left", 0), ("right", 16)]:
            encoded = p.evaluate(
                """shift=>{
                const c=document.createElement('canvas');c.width=320;c.height=240;
                const g=c.getContext('2d'), pixels=g.createImageData(320,240);
                let seed=123;
                for(let y=0;y<240;y++)for(let x=0;x<320;x++){
                   seed=(Math.imul(seed,1664525)+1013904223)>>>0;
                   const b=seed>>>24;
                   pixels.data.set([b,b,b,255],(y*320+(x+320-shift)%320)*4);
                }
                g.putImageData(pixels,0,0);
                return c.toDataURL().split(',')[1];
            }""",
                shift,
            )
            p.set_input_files(
                "#" + side + "-img",
                dict(name=side + ".png", mimeType="image/png", buffer=base64.b64decode(encoded)),
            )
        expect(p.locator("#wall")).to_be_visible()
        p.locator("#wall").evaluate("""el=>{
          const rect=el.getBoundingClientRect();
          for(const [x,y] of [[48,36],[272,204]])el.dispatchEvent(new MouseEvent('click',{
            clientX:rect.left+(x+.5)*rect.width/320,clientY:rect.top+(y+.5)*rect.height/240}));
        }""")
        for field, value in [("baseline", "0.25"), ("offset", "0.5"), ("fov", "90")]:
            p.fill("#survey [name=" + field + "]", value)
        p.once("dialog", lambda d: d.accept())
        p.click("#survey button")
        expect(p.locator("#quality")).to_contain_text("Punti coerenti")
        expect(p.locator("#quality")).to_contain_text("Dispersione")
        expect(p.locator("#save-map")).to_be_disabled()
        assert abs(float(p.input_value("#room-form [name=width]")) - 3.5) < 0.1
        p.locator("#stereo").evaluate("el=>el.open=false")
    else:
        expect(p.locator("#device-room")).to_be_hidden()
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
    p.click("#heat")
    expect(p.locator("#legend")).to_contain_text("3 pz")
    expect(p.locator("#metrics")).to_contain_text("72 m³")
    expect(p.locator("#metrics")).to_contain_text("24 m²")
    for mode in ("plan", "floor", "walk", "orbit", "building"):
        p.select_option("#mode", mode)
        p.locator("#world").press("ArrowUp")
        fits()
    p.select_option("#mode", "building")
    expect(p.locator("#metrics")).to_contain_text("144 m³")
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
