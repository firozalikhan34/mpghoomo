import io
import os
import secrets
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.engine import make_url
from backend.api import create_app, Base, Account, PH, uid, now

ORIGIN="https://testserver"
P="/api/v1"
PW="Test-password-1234"
@pytest.fixture
def instance(tmp_path):
    url=os.getenv("TEST_DATABASE_URL") or "sqlite:///"+str(tmp_path/"test.db")
    if not (make_url(url).database or "").endswith(("_test","test.db")):
        raise RuntimeError("Refuse destructive tests outside dedicated test database")
    app=create_app(url,ORIGIN,False,"test-secret-123456789012345678901234")
    Base.metadata.drop_all(app.state.engine)
    with TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN}) as admin:
        with app.state.factory() as db:
            db.add(Account(id=uid(),email="admin@example.test",password=PH.hash(PW),name="Test admin",role="admin",invite_code=secrets.token_hex(12),referred_by=None,created=now()))
            db.commit()
        yield app,admin
        Base.metadata.drop_all(app.state.engine)

def client(app):
    return TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN})
def reg(c,role,email,via=""):
    r=c.post(P+"/auth/register",json={"name":"Test "+role,"email":email,"password":PW,"role":role,"via":via})
    assert r.status_code==201,r.text
    return r.json()
def login_admin(c):
    r=c.post(P+"/auth/login",json={"email":"admin@example.test","password":PW})
    assert r.status_code==200,r.text
    assert "httponly" in r.headers["set-cookie"].lower()
    return r.json()
def draft(c,kind,data):
    r=c.post(P+"/records",json={"kind":kind,"data":data})
    assert r.status_code==201,r.text
    return r.json()
def decision(c,r,action,note=""):
    resp=c.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":action,"note":note})
    assert resp.status_code==200,resp.text
    return resp.json()
def publish(c,r):
    for act in ["submit","approve","publish"]: r=decision(c,r,act)
    return r
def dest(c,title="Test destination"):
    return draft(c,"destinations",{"title":title,"hindi":"Test","district":"Indore","category":"Nature","latitude":22.4,"longitude":75.8,"description":"Example","source":"https://example.org/source"})
def test_health_auth_roles_and_csrf(instance):
    app,c=instance
    assert c.get(P+"/health").json()["status"]=="ok"
    assert c.get(P+"/records").status_code==401
    assert c.post(P+"/auth/register",json={"name":"X","email":"evil@example.test","password":PW,"role":"admin"}).status_code==422
    u=reg(c,"traveler","user@example.test")
    assert c.get(P+"/auth/me").json()["id"]==u["id"]
    assert c.get(P+"/admin/audit").status_code==403
    assert c.post(P+"/auth/logout",headers={"Origin":"https://evil.example"}).status_code==403
    assert c.post(P+"/auth/logout").status_code==200
    assert c.get(P+"/auth/me").status_code==401
    assert c.post(P+"/auth/login",json={"email":"user@example.test","password":"wrong"}).status_code==401
    assert c.post(P+"/auth/login",json={"email":"user@example.test","password":PW}).status_code==200
def test_review_publication_revision_and_archive(instance):
    app,c=instance;login_admin(c)
    r=dest(c)
    assert c.get(P+"/public/destinations").json()==[]
    assert c.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":"publish"}).status_code==409
    r=publish(c,r)
    assert c.get(P+"/public/destinations/"+r["id"]).json()["data"]["title"]=="Test destination"
    old_version=r["version"]
    response=c.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"title":"Updated draft"}})
    assert response.status_code==200,response.text
    r=response.json()
    assert r["status"]=="draft" and r["published"]
    assert c.get(P+"/public/destinations/"+r["id"]).json()["data"]["title"]=="Test destination"
    assert c.put(P+"/records/"+r["id"],json={"version":old_version,"data":r["data"]}).status_code==409
    r=publish(c,r)
    assert c.get(P+"/public/destinations/"+r["id"]).json()["data"]["title"]=="Updated draft"
    child=publish(c,draft(c,"attractions",{"title":"Trail","category":"Nature","destinationId":r["id"],"source":"https://example.org/source"}))
    assert c.get(P+"/public/attractions?destination_id="+r["id"]).json()[0]["id"]==child["id"]
    assert c.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":"archive","note":"Test"}).status_code==409
    decision(c,child,"archive","Test");decision(c,r,"archive","Test")
    assert c.get(P+"/public/destinations/"+r["id"]).status_code==404
    assert len(c.get(P+"/admin/audit").json())>=8
def test_ownership_media_and_approval(instance):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    with client(app) as creator,client(app) as other:
        reg(creator,"creator","creator@example.test");reg(other,"business","business@example.test")
        assert creator.post(P+"/records",json={"kind":"ads","data":{}}).status_code==403
        assert creator.post(P+"/media",content=b"fake",headers={"Content-Type":"image/png"}).status_code==422
        buf=io.BytesIO();Image.new("RGB",(20,20),"green").save(buf,"PNG")
        m=creator.post(P+"/media",content=buf.getvalue(),headers={"Content-Type":"image/png"})
        assert m.status_code==201,m.text
        media=m.json()
        assert other.get(media["url"]).status_code==404
        assert creator.get(media["url"]).headers["content-type"]=="image/jpeg"
        r=draft(creator,"creators",{"title":"Local creator","category":"Vlogger","mediaId":media["id"],"credit":"Creator","license":"Original work"})
        assert other.put(P+"/records/"+r["id"],json={"version":r["version"],"data":r["data"]}).status_code==403
        r=decision(creator,r,"submit")
        assert creator.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":"approve"}).status_code==403
        r=decision(c,r,"approve");r=decision(c,r,"publish")
        pub=c.get(P+"/public/creators/"+r["id"]).json()
        assert "email" not in pub["data"] and pub["data"]["image"]==media["url"]
        assert other.get(media["url"]).status_code==200
        assert other.get(P+"/records").json()==[]
        bad=draft(other,"businesses",{"title":"Local shop","district":"Indore","location":"Village","category":"Other","destinationId":d["id"]})
        bad=decision(other,bad,"submit")
        assert c.post(P+"/records/"+bad["id"]+"/decision",json={"version":bad["version"],"action":"reject"}).status_code==422
        decision(c,bad,"reject","Need details")
def test_referrals_journey_and_aggregate_counts(instance):
    app,c=instance;login_admin(c);d=publish(c,dest(c))
    with client(app) as first,client(app) as second:
        u=reg(first,"traveler","first@example.test");reg(second,"traveler","second@example.test",u["invite_code"])
        assert first.get(P+"/auth/me").json()["referred_registrations"]==1
        assert second.put(P+"/journey/"+d["id"],json={"saved":True,"visited":True}).status_code==200
        assert first.get(P+"/journey").json()==[]
        assert second.get(P+"/journey").json()[0]["visited"] is True
        assert second.post(P+"/events",json={"event":"destination_view","destination_id":d["id"]}).status_code==202
        assert second.post(P+"/events",json={"event":"invalid"}).status_code==422
        metrics=c.get(P+"/admin/metrics").json()
        assert metrics["referred_registrations"]==1 and metrics["accounts"]==2 and metrics["events"][0]["count"]==1
def test_validation_sources_and_rights(instance):
    app,c=instance;login_admin(c)
    assert c.post(P+"/records",json={"kind":"destinations","data":{"title":"bad"}}).status_code==422
    d=publish(c,dest(c))
    assert c.post(P+"/records",json={"kind":"reels","data":{"title":"Fake","category":"Short","creator":"Fake","destinationId":d["id"],"source":"https://youtube.com.evil.test/watch?v=abc"}}).status_code==422
    r=draft(c,"gallery",{"title":"Photo","destinationId":d["id"],"location":"MP","credit":"Author","license":"Rights not confirmed","image":"https://example.org/photo.jpg","source":"https://example.org/source"})
    r=decision(c,r,"submit")
    assert c.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":"approve"}).status_code==422
    assert c.post(P+"/records",json={"kind":"ads","data":{"title":"Campaign","advertiser":"Shop","category":"Homepage banner","source":"https://example.org/","start":"2026-99-99"}}).status_code==422
