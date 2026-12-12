import os
import pytest
from app import create_app, db, Student, User, Audit
from werkzeug.security import generate_password_hash

@pytest.fixture
def app():
    app = create_app({"TESTING":True,"SECRET_KEY":"test-secret","SQLALCHEMY_DATABASE_URI":os.environ.get("CAMPUS_TEST_DATABASE_URL","sqlite://"),"RATELIMIT_ENABLED":False,
                      "SESSION_COOKIE_SECURE":False,"WTF_CSRF_ENABLED":False})
    with app.app_context():
        db.create_all()
        a = Student(roll="A001", name="Sample One", department="CCB", semester=5)
        b = Student(roll="B002", name="Sample Two", department="CSE", semester=5)
        db.session.add_all([a,b]); db.session.flush()
        for username,role,student_id in [("admin","admin",None),("client","client",a.id)]:
            db.session.add(User(username=username, role=role, student_id=student_id,
                password_hash=generate_password_hash("sample-test-password")))
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()

def signin(c, name, addr="127.0.0.1"):
    return c.post("/login", data={"username":name,"password":"sample-test-password"},
                  environ_overrides={"REMOTE_ADDR":addr})

def test_login_required(app):
    assert app.test_client().get("/").status_code == 302

def test_client_record_scope_and_write_denial(app):
    c = app.test_client()
    assert signin(c,"client","192.168.1.101").status_code == 302
    r = c.get("/",environ_overrides={"REMOTE_ADDR":"192.168.1.101"})
    assert b"Sample One" in r.data and b"Sample Two" not in r.data
    assert b"No matching records." in c.get("/?q=Sample+Two").data
    assert b"<td>Sample Two</td>" not in c.get("/?q=Sample+Two").data
    assert c.get("/students/new").status_code == 403
    assert c.post("/students/new").status_code == 403
    assert c.post("/students/2/edit").status_code == 403
    assert c.post("/students/2/delete").status_code == 403

def test_remote_admin_login_denied(app):
    c = app.test_client()
    r = signin(c,"admin","192.168.1.101")
    assert r.status_code == 200
    assert c.get("/").status_code == 302

def test_admin_crud_and_audit(app):
    c = app.test_client()
    assert signin(c,"admin").status_code == 302
    data = {"roll":"C003","name":"Sample Three","department":"CCB","semester":"5","attendance":"80","marks":"90"}
    assert c.post("/students/new",data=data).status_code == 302
    with app.app_context():
        row = db.session.scalar(db.select(Student).where(Student.roll=="C003"))
        assert row is not None
        rid = row.id
    data["marks"] = "95"
    assert c.post(f"/students/{rid}/edit",data=data).status_code == 302
    with app.app_context():
        assert db.session.get(Student,rid).marks == 95
    assert c.post(f"/students/{rid}/delete").status_code == 302
    with app.app_context():
        assert db.session.get(Student,rid) is None
        assert db.session.scalar(db.select(db.func.count()).select_from(Audit)) == 3

def test_admin_session_cannot_move_to_lan(app):
    c = app.test_client()
    signin(c,"admin")
    assert c.get("/",environ_overrides={"REMOTE_ADDR":"192.168.1.105"},
                 headers={"X-Forwarded-For":"127.0.0.1"}).status_code == 403

def test_csrf_required(app):
    app.config["WTF_CSRF_ENABLED"] = True
    assert app.test_client().post("/login",data={"username":"admin"}).status_code == 400

def test_health(app):
    assert app.test_client().get("/health").json == {"status":"ready"}


def test_cloud_admin_requires_https_and_explicit_enable(app):
    app.config.update(CAMPUS_MODE="cloud", CAMPUS_CLOUD_ADMIN=False, SESSION_COOKIE_SECURE=True)
    c = app.test_client()
    data = {"username":"admin","password":"sample-test-password"}
    assert c.post("/login",data=data,base_url="https://example.test").status_code == 200
    app.config["CAMPUS_CLOUD_ADMIN"] = True
    assert c.post("/login",data=data,base_url="http://example.test").status_code == 200
    assert c.post("/login",data=data,base_url="https://example.test").status_code == 302
    assert c.get("/students/new",base_url="https://example.test").status_code == 200

def test_cloud_client_still_read_only(app):
    app.config.update(CAMPUS_MODE="cloud", CAMPUS_CLOUD_ADMIN=True, SESSION_COOKIE_SECURE=True)
    c = app.test_client()
    assert c.post("/login",data={"username":"client","password":"sample-test-password"},base_url="https://example.test").status_code == 302
    assert c.get("/students/new",base_url="https://example.test").status_code == 403

def test_live_api_scope_and_update(app):
    admin = app.test_client()
    client = app.test_client()
    assert admin.get("/api/records").status_code == 302
    assert signin(admin,"admin").status_code == 302
    assert signin(client,"client","192.168.1.101").status_code == 302
    assert b"Sample Two" not in client.get("/").data
    rows = client.get("/api/records").json["records"]
    assert len(rows)==1 and rows[0]["roll"]=="A001"
    assert client.get("/api/records?q=B002").json["records"] == []
    with app.app_context():
        student_id = db.session.scalar(db.select(Student.id).where(Student.roll=="A001"))
    assert admin.post(f"/students/{student_id}/edit",data={"roll":"A001","name":"Sample One","department":"CCB","semester":"5","marks":"97","attendance":"80"}).status_code == 302
    assert client.get("/api/records").json["records"][0]["marks"]==97
    assert client.get("/control").status_code==403
    assert client.get("/api/control").status_code==403
    assert client.post("/control/backup").status_code==403
    assert admin.get("/api/control").json["recent_accounts"]==1
    client.post("/logout")
    assert admin.get("/api/control").json["recent_accounts"]==0

def test_qr_and_control_access(app):
    app.config["CAMPUS_LAN_URLS"]=("http://192.168.50.100:8000",)
    c=app.test_client()
    signin(c,"admin")
    assert c.get("/control").status_code==200
    qr=c.get("/control/qr/0")
    assert qr.status_code==200 and qr.mimetype=="image/svg+xml" and b"<svg" in qr.data
    assert c.get("/control/qr/1").status_code==404
    assert c.get("/control",environ_overrides={"REMOTE_ADDR":"192.168.50.101"}).status_code==403

def test_portable_snapshot_and_restore(tmp_path):
    from portable_start import prepare, restore_database
    from pathlib import Path
    import sqlite3
    app, passwords=prepare(tmp_path)
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Student))==3
    backup=app.extensions["campus_backup_now"]()
    assert backup.is_file()
    with app.app_context():
        row=db.session.scalar(db.select(Student).where(Student.roll=="DEMO003"))
        db.session.delete(row);db.session.commit();db.session.remove();db.engine.dispose()
    reopened,_=prepare(tmp_path)
    with reopened.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Student))==2
        db.session.remove();db.engine.dispose()
    restore_database(tmp_path, backup)
    with sqlite3.connect(tmp_path/"campus-demo.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM student").fetchone()[0]==3

def test_rank_lan_addresses():
    from portable_start import rank_addresses
    results = rank_addresses(
        [{"ip":"192.168.29.41","name":"Wi-Fi"},{"ip":"169.254.1.2","name":"Disconnected"}],
        ["172.20.0.1","192.168.29.41","127.0.0.1","8.8.8.8","169.254.1.2"],"172.20.0.1")
    assert results == [("192.168.29.41","Wi-Fi"),("172.20.0.1","Other LAN interface")]
    assert rank_addresses([],["192.168.1.10","192.168.2.20"],"192.168.2.20")[0][0]=="192.168.2.20"
    assert rank_addresses([],["127.0.0.1","0.0.0.0","224.0.0.1"],None)==[]

def test_qr_interface_selector(app):
    app.config.update(CAMPUS_LAN_URLS=("http://192.168.29.41:8000","http://172.20.0.1:8000"),
                      CAMPUS_LAN_LABELS=("Wi-Fi","Other LAN interface"))
    c=app.test_client()
    assert signin(c,"admin").status_code==302
    first=c.get("/control").data
    second=c.get("/control?interface=1").data
    assert b'<img width="208" height="208"' in first
    import re
    from urllib.parse import urlsplit, parse_qs
    def qr_target(page):
        src = re.search(rb'id="network-qr"[^>]+src="([^"]+)"',page).group(1).decode()
        return parse_qs(urlsplit(src).query)["url"][0]
    assert qr_target(first) == "http://192.168.29.41:8000"
    assert qr_target(second) == "http://172.20.0.1:8000"
    assert qr_target(c.get("/control?interface=999").data) == "http://192.168.29.41:8000"
    assert c.get("/control/qr/0").data != c.get("/control/qr/1").data
    client=app.test_client()
    assert signin(client,"client").status_code==302
    assert client.get("/control?interface=1").status_code==403

def test_discovery_changes_and_fallback(tmp_path):
    from network_discovery import NetworkDiscovery, persistent_name
    candidates=[("192.168.50.100","Wi-Fi")]
    class Publisher:
        def __init__(self): self.calls=[];self.fail=False
        def publish(self,ip,port,name):
            self.calls.append((ip,port,name))
            if self.fail: raise OSError("multicast unavailable")
        def close(self): pass
    pub=Publisher()
    name=persistent_name(tmp_path)
    assert persistent_name(tmp_path)==name
    d=NetworkDiscovery(lambda:list(candidates),8000,name,publisher=pub)
    d.refresh(); first=d.snapshot()
    assert first["discovery"]=="advertised" and first["hostname_url"].endswith(".local:8000")
    d.refresh();assert d.snapshot()["revision"]==first["revision"] and len(pub.calls)==1
    candidates[:]=[("192.168.51.100","Ethernet")]
    d.refresh(); second=d.snapshot()
    assert second["revision"]>first["revision"] and second["interfaces"][0]["url"]=="http://192.168.51.100:8000"
    assert second["hostname_url"]==first["hostname_url"]
    candidates.clear();d.refresh()
    assert d.snapshot()["discovery"]=="no-interface" and not d.snapshot()["hostname_url"]
    candidates.append(("192.168.52.100","Wi-Fi"));pub.fail=True;d.refresh()
    assert d.snapshot()["discovery"]=="unavailable" and d.snapshot()["interfaces"]
    pub.fail=False;d.refresh()
    assert d.snapshot()["discovery"]=="advertised"
    d.close()
    local=NetworkDiscovery(lambda:list(candidates),8000,name,enabled=False,local_only=True,publisher=pub)
    before=len(pub.calls);local.refresh()
    assert not local.snapshot()["interfaces"] and len(pub.calls)==before
    local.close()

def test_dynamic_qr_requires_current_url_and_admin(app):
    class Discovery:
        def snapshot(self):
            return {"revision":2,"interfaces":[{"url":"http://192.168.50.111:8000","label":"Wi-Fi"}],
                    "hostname_url":"http://campusos-test.local:8000","discovery":"advertised","mode":"lan","last_checked":123}
    app.extensions["campus_network"]=Discovery()
    c=app.test_client();assert signin(c,"admin").status_code==302
    assert c.get("/api/control").json["network"]["revision"]==2
    assert c.get("/control/qr",query_string={"url":"http://192.168.50.111:8000"}).mimetype=="image/svg+xml"
    assert c.get("/control/qr",query_string={"url":"http://campusos-test.local:8000"}).status_code==200
    assert c.get("/control/qr",query_string={"url":"http://192.168.50.100:8000"}).status_code==404
    assert c.get("/control/qr",query_string={"url":"https://example.com"}).status_code==404
    client=app.test_client();assert signin(client,"client").status_code==302
    assert client.get("/control/qr",query_string={"url":"http://campusos-test.local:8000"}).status_code==403
    assert client.get("/api/control").status_code==403

def test_explicit_local_bind_without_default_route():
    from portable_start import local_bind_available
    assert local_bind_available("127.0.0.1")
    assert not local_bind_available("192.0.2.123")

def test_real_mdns_registration():
    from network_discovery import MDNSPublisher, SERVICE_TYPE
    from zeroconf import IPVersion, Zeroconf
    import secrets
    name="campusos-ci-"+secrets.token_hex(5)
    publisher=MDNSPublisher()
    try:
        publisher.publish("127.0.0.1",8765,name)
        assert publisher.info.server == name+".local."
        assert publisher.info.port == 8765
        # Verify the actual registered service from an independent local receiver.
        with Zeroconf(interfaces=["127.0.0.1"],ip_version=IPVersion.V4Only) as reader:
            found=reader.get_service_info(SERVICE_TYPE,name+"."+SERVICE_TYPE,timeout=5000)
            assert found is not None and found.port==8765
            assert found.parsed_addresses()==["127.0.0.1"]
    finally:
        publisher.close()

def test_v2_academic_scope_analytics_and_reports(app):
    from app import AcademicEntry
    admin=app.test_client(); client=app.test_client()
    assert signin(admin,"admin").status_code==302
    assert signin(client,"client").status_code==302
    with app.app_context():
        a=db.session.scalar(db.select(Student.id).where(Student.roll=="A001"))
        b=db.session.scalar(db.select(Student.id).where(Student.roll=="B002"))
    for sid,subject in [(a,"Cloud Computing"),(b,"Private Subject")]:
        payload={"student_id":str(sid),"subject":subject,"kind":"marks","day":"2026-12-11","value":"88"}
        assert admin.post("/academics/add",data=payload).status_code==302
    assert b"Cloud Computing" in client.get("/academics").data
    assert b"Private Subject" not in client.get("/academics").data
    assert client.post("/academics/add").status_code==403
    assert b"Private Subject" in admin.get("/academics").data
    report=client.get("/reports.csv")
    assert report.status_code==200 and b"A001" in report.data and b"B002" not in report.data
    assert admin.get("/analytics").status_code==200
    assert client.get("/analytics").status_code==200
    assert b"1 authorized student record(s)." in client.post("/assistant",data={"question":"student count"}).data
    assert b"2 authorized student record(s)." in admin.post("/assistant",data={"question":"student count"}).data
    assert b"read-only" in client.post("/assistant",data={"question":"delete all records"}).data
    assert client.get("/audit").status_code==403
    assert admin.get("/audit").status_code==200

def test_v2_announcements_and_account_revocation(app):
    admin=app.test_client();client=app.test_client()
    signin(admin,"admin");signin(client,"client")
    assert client.post("/announcements",data={"title":"x","body":"x"}).status_code==403
    assert admin.post("/announcements",data={"title":"Exam reminder","body":"Fictional notice"}).status_code==302
    assert b"Exam reminder" in client.get("/announcements").data
    assert client.get("/accounts").status_code==403
    with app.app_context():
        sid=db.session.scalar(db.select(Student.id).where(Student.roll=="A001"))
    with app.app_context():
        uid=db.session.scalar(db.select(User.id).where(User.username=="client"))
    assert admin.post(f"/accounts/{uid}/reset",data={"password":"changed-test-password","confirm_password":"changed-test-password"}).status_code==302
    assert client.get("/api/records").status_code==302
    assert signin(client,"client").status_code==200
    assert client.post("/login",data={"username":"client","password":"changed-test-password"}).status_code==302
    assert client.get("/api/records").status_code==200

def test_v2_intelligence_uses_real_statistics_and_safe_csv():
    from intelligence import summarize,answer,csv_cell
    stats=summarize([(80,90),(60,None),(None,30)])
    assert stats["average_attendance"]==70 and stats["average_marks"]==60
    assert stats["attendance_below_75"]==1 and stats["marks_below_40"]==1
    assert "70" in answer("average attendance",stats)
    assert csv_cell("=1+1")=="'=1+1"
    assert csv_cell("normal")=="normal"

def test_v2_encrypted_snapshot(tmp_path):
    from vault import seal_bytes,unseal_bytes,save_new
    from cryptography.exceptions import InvalidTag
    import sqlite3
    p=tmp_path/"original.sqlite3"
    con=sqlite3.connect(p)
    con.execute("CREATE TABLE records (value TEXT)")
    con.execute("INSERT INTO records VALUES ('fictional-test')");con.commit();con.close()
    data=p.read_bytes();password="synthetic-test-passphrase"
    encrypted=seal_bytes(data,password)
    assert b"fictional-test" not in encrypted and unseal_bytes(encrypted,password)==data
    with pytest.raises(InvalidTag):unseal_bytes(encrypted,"wrong-test-passphrase")
    with pytest.raises(InvalidTag):unseal_bytes(encrypted[:-1]+bytes([encrypted[-1]^1]),password)
    path=save_new(tmp_path/"archive.campusvault",encrypted)
    with pytest.raises(FileExistsError):save_new(path,encrypted)

def test_v2_additive_upgrade_preserves_existing_records(tmp_path):
    from portable_start import prepare
    from app import AcademicEntry, Announcement
    first,_=prepare(tmp_path)
    with first.app_context():
        row=db.session.scalar(db.select(Student).where(Student.roll=="DEMO001"));row.marks=99
        db.session.commit()
        AcademicEntry.__table__.drop(db.engine);Announcement.__table__.drop(db.engine)
        db.session.remove();db.engine.dispose()
    second,_=prepare(tmp_path)
    with second.app_context():
        assert db.session.scalar(db.select(Student).where(Student.roll=="DEMO001")).marks==99
        assert db.session.scalar(db.select(db.func.count()).select_from(AcademicEntry))==0
        assert db.session.scalar(db.select(db.func.count()).select_from(Announcement))==0
        db.session.remove();db.engine.dispose()

def test_rc2_create_and_reset_distinct_actions(app):
    admin=app.test_client(); client=app.test_client()
    assert signin(admin,"admin").status_code==302
    with app.app_context():
        sid=db.session.scalar(db.select(Student.id).where(Student.roll=="B002"))
    password="synthetic-client-passphrase"
    data={"username":"student-04","password":password,"confirm_password":password,"student_id":str(sid)}
    r=admin.post("/accounts",data=data,follow_redirects=True)
    assert b"Client account created." in r.data
    assert client.post("/login",data={"username":"student-04","password":password}).status_code==302
    assert client.get("/api/records").json["records"][0]["roll"]=="B002"
    data["password"]=data["confirm_password"]="different-test-passphrase"
    assert b"Username already exists" in admin.post("/accounts",data=data,follow_redirects=True).data
    assert client.get("/api/records").status_code==200
    with app.app_context():
        uid=db.session.scalar(db.select(User.id).where(User.username=="student-04"))
        aid=db.session.scalar(db.select(User.id).where(User.username=="admin"))
    assert client.post(f"/accounts/{uid}/reset",data=data).status_code==403
    assert admin.post(f"/accounts/{aid}/reset",data=data).status_code==403
    assert b"Passwords do not match" in admin.post(f"/accounts/{uid}/reset",data={"password":data["password"],"confirm_password":"mismatch"}).data
    assert client.get("/api/records").status_code==200
    assert admin.post(f"/accounts/{uid}/reset",data=data).status_code==302
    assert client.get("/api/records").status_code==302
    assert client.post("/login",data={"username":"student-04","password":password}).status_code==200
    assert client.post("/login",data={"username":"student-04","password":data["password"]}).status_code==302
