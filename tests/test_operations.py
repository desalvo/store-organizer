from datetime import datetime, timedelta, timezone
import io
import json
from unittest.mock import patch
import zipfile

import pytest

from app import db, maintenance as jobs, reports
from app.catalog import Article
from app.plugins import registry
from app.restore_files import stage_backup


def sample():
    db.upsert_article(Article("XA","=formula",brand="Beta",category="Sensori",price="2.50"))
    return db.create_article_batch("XA",8,"2026-03-04",batch_code="LOT-9",purchase_unit_price="3,50",location="Scaffale")


def upload(client,headers,batch):
    answer = client.post(f"/batches/{batch['id']}/documents",headers=headers,
                         data={"document":(io.BytesIO(b"%PDF-1.6 test"),"ricevuta.pdf"),"kind":"Fattura"})
    assert answer.status_code==302
    return db.list_batch_documents(batch["id"])[0]


def test_statistics_history_and_reports(login):
    client,h = login()
    lot = sample()
    db.upsert_article(Article("XB","Motore",brand="Alfa",price="5",currency="USD"),quantity=4)
    db.update_article_batch(lot["id"],6,batch_date=lot["batch_date"],purchase_unit_price="4.25")
    page = client.get("/statistics")
    assert page.status_code==200 and b"25.50" in page.data and page.data.count(b"<polyline")==3
    assert b"20.00" in client.get("/statistics?currency=USD").data
    assert b"=formula" not in client.get("/statistics?brand=Alfa").data.split(b"<tbody>")[1]
    assert b"Motore" not in client.get("/statistics?barcode=XA").data.split(b"<tbody>")[1]
    csv = client.get("/statistics?export=articoli&brand=Beta").data
    assert b"XA;'=formula" in csv and b"Motore" not in csv
    assert b"LOT-9;2026-03-04;Scaffale;6;4.25" in client.get("/statistics?export=giacenze").data
    assert b"lotto;-2;6" in client.get("/statistics?export=movimenti").data
    assert client.get("/statistics?start=bad").status_code==400
    db.update_article_quantity("XA",0)
    db.delete_article("XA")
    assert b"eliminazione" in client.get("/statistics?barcode=XA").data


def test_carry_forward_and_currency():
    def event(code,q,p,d,c="EUR",reason="lotto"):
        return dict(barcode=code,quantity=q,price=p,currency=c,name=code,
                    created_at=f"2026-05-0{d}",reason=reason)
    events = [event("A",5,"3.20",1,reason="apertura"),event("B",2,"4.80",2),event("A",4,"7",3,"USD")]
    pts,_,up,down = reports.series(events,"EUR",datetime(2026,5,3).date(),None)
    assert [(p[1],str(p[2])) for p in pts]==[(7,"4.00"),(6,"4.80")]
    assert (up,down)==(0,1)
    assert reports.price("NaN") is None


def test_archive_survives_and_restores(login,tmp_path):
    client,h = login()
    lot = sample()
    doc = upload(client,h,lot)
    db.delete_article_batch(lot["id"])
    db.delete_article("XA")
    assert db.get_batch_document(doc["id"])["article_name"]=="=formula"
    page = client.get("/documents?q=LOT-9&kind=Fattura")
    assert page.status_code==200 and b"ricevuta.pdf" in page.data
    path = f"/batches/{lot['id']}/documents/{doc['id']}"
    assert client.get(path).data.startswith(b"%PDF")
    folder = tmp_path/"data"/".vision"
    folder.mkdir(parents=True)
    (folder/"settings.json").write_text('{"provider":"off"}')
    assert client.post("/admin/backups",headers=h,data={"op":"run","destination":"volume"}).status_code==302
    jobs.tick()
    target = tmp_path/"recovered"
    archive = next(jobs.backup_dir().glob("*.zip"))
    stage_backup(archive,target)
    assert (target/"data"/".vision"/"settings.json").read_bytes()==(folder/"settings.json").read_bytes()
    assert (target/"uploads"/"batches"/str(lot["id"])/doc["stored_filename"]).read_bytes()==client.get(path).data
    action = f"/documents/{doc['id']}"
    assert client.post(action,headers=h,data={"op":"delete"}).status_code==400
    assert client.post(action,headers=h,data={"op":"delete","confirm":"1"}).status_code==302
    assert client.get(path).status_code==404
    assert not list((tmp_path/"uploads"/"batches").rglob("*.pdf"))


def test_retention_and_permissions(login):
    client,h = login()
    lot = sample()
    doc = upload(client,h,lot)
    url = f"/documents/{doc['id']}"
    db.upsert_user("read","Reader","","local","read",role="reader", warehouse_ids=[1])
    reader,rh = login("read","read")
    for path in ("/documents","/admin/plugins","/admin/audit","/admin/backups",f"/batches/{lot['id']}/documents/{doc['id']}"):
        assert reader.get(path).status_code!=200
    assert b"ricevuta.pdf" not in reader.get("/api/articles").data
    assert reader.post(url,headers=rh,data={"op":"delete","confirm":"1"}).status_code==302
    assert db.get_batch_document(doc["id"])
    data = {"op":"retention","retain_until":"2000-01-01","confirm":"1"}
    assert client.post(url,headers=h,data=data).status_code==400
    tomorrow = jobs.now()+timedelta(days=1)
    data["retain_until"] = str(tomorrow.date())
    assert client.post(url,headers=h,data=data).status_code==302
    jobs.tick()
    assert db.get_batch_document(doc["id"])
    jobs.tick(tomorrow)
    assert not db.get_batch_document(doc["id"])


def test_audit_search_and_purge(login):
    client,h = login()
    db.add_audit_log("Ada","adjust","XA")
    db.execute("UPDATE audit_log SET created_at='2024-01-02' WHERE actor='Ada'")
    assert b"adjust" in client.get("/admin/audit?actor=Ada&q=XA&start=2024-01-02&end=2024-01-02&export=csv").data
    assert b"adjust" not in client.get("/admin/audit?actor=Bob&export=csv").data
    url = "/admin/audit/retention"
    assert client.post(url,headers=h,data={"op":"purge","before":"2025-01-01"}).status_code==400
    assert client.post(url,headers=h,data={"op":"purge","before":"2025-01-01","confirm":"1"}).status_code==302
    assert not db.fetchone("SELECT * FROM audit_log WHERE actor='Ada'")
    assert db.fetchone("SELECT * FROM audit_log WHERE action='audit_purge'")
    db.execute("UPDATE audit_log SET created_at='2024-01-02' WHERE action='audit_purge'")
    assert client.post(url,headers=h,data={"op":"schedule","days":"7","confirm":"1"}).status_code==302
    jobs.tick()
    assert not db.fetchone("SELECT * FROM audit_log WHERE action='audit_purge'")
    assert db.fetchone("SELECT * FROM audit_log WHERE action='audit_auto_purge'")
    assert not db.fetchone("SELECT * FROM audit_log WHERE ip_address<>'' OR user_agent<>''")


def test_schedule_claim_and_s3(login,monkeypatch):
    client,h = login()
    sample()
    assert client.get("/admin/backups").status_code==200
    data = dict(op="schedule",time="02:10",frequency="weekly",weekday="0",destination="volume")
    assert client.post("/admin/backups",headers=h,data=data).status_code==302
    stamp = datetime(2099,1,1,2,11,tzinfo=timezone.utc)
    assert jobs.latest_slot(jobs.schedule(),stamp).weekday()==0
    jobs.tick(stamp)
    jobs.tick(stamp)
    assert len(list(jobs.backup_dir().glob("*.zip")))==1
    jobs.tick(stamp+timedelta(days=7))
    paths = list(jobs.backup_dir().glob("*.zip"))
    assert len(paths)==2
    for path in paths:
        with zipfile.ZipFile(path) as zf:
            assert not any(".backups" in n for n in zf.namelist())
    monkeypatch.setenv("SO_BACKUP_S3_BUCKET","fixture")
    with patch("boto3.client") as service:
        store = {}
        def send(buf,bucket,key,**kwargs):
            store[bucket,key]=buf.read()
        service.return_value.upload_fileobj.side_effect=send
        service.return_value.head_object.side_effect=lambda Bucket,Key:{"ContentLength":len(store[Bucket,Key])}
        name,length = jobs.store_backup("s3",stamp)
        assert len(store["fixture","store-organizer/"+name])==length
        assert zipfile.is_zipfile(io.BytesIO(next(iter(store.values()))))


def test_catalogue_install_manage_and_reject(login,monkeypatch):
    client,h = login()
    sample()
    url = "/admin/plugins"
    monkeypatch.setattr(registry,"download",lambda name:(registry.ROOT/name).read_bytes())
    assert client.get(url).status_code==200
    choices,_ = registry.catalog()
    for entry in choices.values():
        registry.package(entry)
    item = choices["riordino"]
    def op(name,key="riordino",**values):
        return client.post(url,headers=h,data=dict(op=name,key=key,**values))
    assert op("install",digest="wrong").status_code==409
    assert op("install",digest=item["sha256"]).status_code==302
    assert not registry.installed()["riordino"]["enabled"]
    assert op("enable").status_code==302
    export = "/statistics?export=plugin-riordino"
    assert b"XA;" in client.get(export+"&threshold=10").data and b"XA;" not in client.get(export).data
    assert op("disable").status_code==302 and client.get(export).status_code==400
    assert op("remove").status_code==400
    assert op("remove",confirm="1").status_code==302
    assert not registry.installed()
    assert op("remove","inventree",confirm="1").status_code==302
    assert client.get("/admin/import/inventree").status_code==302
    for name in ("install","enable"):
        assert op(name,"inventree").status_code==302
    assert client.get("/admin/import/inventree").status_code==200
    with pytest.raises(ValueError):
        registry.verify(item,b"altered")
    assert not registry.compatible(dict(item,minimum="100.0.0"))
    with pytest.raises(ValueError):
        registry.parse(json.dumps(dict(schema=1,plugins=[dict(item,id="../x")])))


def test_compatible_plugin_update_and_notification(login, monkeypatch):
    import hashlib
    import json
    from app.plugins.workshop.store import read
    c,h=login()
    root = "/admin/plugins"
    monkeypatch.setattr(registry, "download", lambda name:(registry.ROOT/name).read_bytes())
    original = registry.catalog(refresh=True)[0]["riordino"]
    registry.change("riordino", "install", original, registry.package(original))
    registry.change("riordino", "enable")
    doc = json.loads(registry.package(original))
    doc["version"] = "1.1.0"
    package = json.dumps(doc).encode()
    newer = dict(original, version=doc["version"], sha256=hashlib.sha256(package).hexdigest())
    catalog = json.dumps(dict(schema=1,plugins=[original, newer])).encode()
    monkeypatch.setattr(registry,"download",lambda name:catalog if name=="catalog.json" else package)
    assert c.post(root,headers=h,data=dict(op="refresh")).status_code==302
    news=c.post(root+"/updates",headers=h)
    assert news.json["updates"][0]["ready"] and news.json["updates"][0]["version"]=="1.1.0"
    assert 'id="extension-riordino"' in c.get(root).text
    update=dict(op="update",key="riordino",digest=newer["sha256"])
    assert c.post(root,headers=h,data=dict(update,from_version="0.9.9")).status_code==409
    assert c.post(root,headers=h,data=dict(update,from_version="1.0.0")).status_code==302
    assert registry.installed()["riordino"]["enabled"]
    assert read("extension_archive","riordino@1.0.0")["entry"]==original
    assert c.post(root+"/updates",headers=h).json==dict(updates=[])
