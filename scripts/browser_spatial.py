"""Exercise browser QR detection with generated shelf labels and a synthetic camera."""

import base64
import os
import re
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
    assert p.evaluate("""() => {const ids=Array.from(document.querySelectorAll('#studio[id],#studio [id],.sp-editor [id]'),e=>e.id);return document.querySelectorAll('#studio').length===1 && ids.length===new Set(ids).size}""")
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
    # Exercise the actual editor and native envelopes, with synthetic metric fixtures.
    p.set_viewport_size(dict(width=width, height=844))
    def state():
        return ctx.request.get("/api/spatial/v1/map").json()["plan"]["rooms"]
    def save():
        p.once("dialog", lambda d: d.accept())
        p.click("#save-map")
        expect(p.locator("#save-map")).to_be_disabled()
        expect(p.locator("#edit-status")).to_contain_text("Salvato")
    def apply(selector):
        with p.expect_response("**/api/spatial/v1/preview") as preview:
            p.click(selector)
        assert preview.value.ok, preview.value.text()
        expect(p.locator(".sp-editor")).not_to_have_attribute("inert", "")

    p.select_option("#mode","plan")
    p.select_option("#tool", "storage")
    apply("#drop-item")
    expect(p.locator("#item option")).to_have_count(2)
    p.locator("#objects").evaluate("el=>el.open=true")
    p.fill("#object-form [name=title]","Armadio")
    p.fill("#object-form [name=width]","1.4")
    apply("#object-form button:not([type])")
    p.locator("#world").scroll_into_view_if_needed()
    box=p.locator("#world").bounding_box()
    scale=.8*min(box["width"]/6,(box["height"]-36)/4)
    def drag(x,z,u,v):
        def move(x,z):
            p.mouse.move(box["x"]+box["width"]/2+scale*(x-3),
                         box["y"]+box["height"]/2+12+scale*(z-2),steps=6)
        move(x,z)
        p.mouse.down()
        move(u,v)
        with p.expect_response("**/api/spatial/v1/preview") as preview:
            p.mouse.up()
        assert preview.value.ok,preview.value.text()
        expect(p.locator(".sp-editor")).not_to_have_attribute("inert", "")
    drag(3,2,4,2.4)
    drag(4.7,2.675,5.25,3)
    save()
    lab=next(r for r in state() if r["building"]==key and r["name"]=="Lab")
    assert lab["objects"][0]["width"]>1.8,lab
    def detection(i,kind,x,y,z,w,h,d):
        return dict(id=str(i),kind=kind,category=kind,confidence="high",width=w,height=h,depth=d,
                    transform=[1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1])
    scan=dict(source="RoomPlan",detections=[detection(1,"wall",3,1.5,0,6,3,.04),
          detection(2,"door",1,1,0,.9,2,.05),detection(3,"window",4,1.7,0,1.2,1.1,.05),
          detection(4,"object",2,.4,2,1,.8,.6)])
    scan["detections"][-1]["category"]="table"
    for i in range(2):
        scan["detections"][-1]["id"]=str(i+5)
        scan["detections"][-1]["transform"][12]=2+i*.05
        p.evaluate("scan=>window.storeRoom(scan)",scan)
        apply("#scan-merge")
        expect(p.locator("#item option")).to_have_count(6)
    save()
    lab=next(r for r in state() if r["building"]==key and r["name"]=="Lab")
    assert len(lab["anchors"])==2 and len(lab["shelves"])==1
    assert {o["kind"] for o in lab["objects"]}=={"storage","wall","door","window","table"}
    assert p.evaluate("""()=>window.roomModel.capture({source:'ARCore',dimensions:[4,3,2.8],
        points:[[0,0,0],[4,0,0],[4,0,3]],detections:[{category:'VERTICAL',kind:'surface',width:1,depth:2,
        transform:[1,0,0,0,0,0,1,0,0,1,0,0,1,1,1,1]}]}).objects[0].height""")==2
    p.select_option("#mode","ray")
    expect(p.locator("#world")).to_have_attribute("data-render",re.compile(r"^[3-9]\d{2}$|^1\d{3}$"),timeout=30000)
    p.locator("#world").press("w")
    p.click("#expand")
    expect(p.locator("#studio")).to_have_class("immersive")
    expect(p.locator("#world")).to_have_attribute("data-render",re.compile(r"^[3-9]\d{2}$|^1\d{3}$"),timeout=30000)
    if os.environ.get("MAPPER_SCREEN"):
        p.locator("#world").screenshot(path=str(os.environ["MAPPER_SCREEN"])+str(width)+'.png')
    p.click("#expand")
    expect(p.locator("#studio")).not_to_have_class("immersive")
    p.select_option("#mode","plan")
    p.locator("#versions").evaluate("el=>el.open=true")
    expect(p.locator("#past option").first).to_be_attached()
    p.once("dialog", lambda d:d.accept())
    p.click("#rollback")
    expect(p.locator("#item option")).to_have_count(2)
    p.once("dialog", lambda d:d.accept())
    p.click("#clear-history")
    expect(p.locator("#past option")).to_have_count(0)
    fits()
    print(engine, width, "QR / AR / floors / GLB OK")
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        engine = os.getenv("SPATIAL_BROWSER", "chromium")
        app = getattr(pw, engine)
        for width in (390, 1440):
            browser = app.launch(
                executable_path=os.getenv("CHROMIUM_BIN") if engine == "chromium" else app.executable_path
            )
            try:
                run(browser, width, engine)
            finally:
                browser.close()
