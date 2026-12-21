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
    def fake_phone(token):
        from fastapi import HTTPException
        if not token.startswith("test-phone-"): raise HTTPException(401,"Invalid token")
        suffix=token.removeprefix("test-phone-")
        if not suffix.isdigit() or len(suffix)!=9: raise HTTPException(401,"Invalid token")
        return {"uid":token,"phone_number":"+919"+suffix,"auth_time":now(),"firebase":{"sign_in_provider":"phone"}}
    app=create_app(url,ORIGIN,False,"test-secret-123456789012345678901234",phone_verifier=fake_phone)
    Base.metadata.drop_all(app.state.engine)
    with TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN}) as admin:
        with app.state.factory() as db:
            db.add(Account(id=uid(),email="admin@example.test",password=PH.hash(PW),name="Test admin",role="admin",invite_code=secrets.token_hex(12),referred_by=None,created=now()))
            db.commit()
        yield app,admin
        Base.metadata.drop_all(app.state.engine)

def client(app):
    return TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN})
def reg(c,role,email,via="",destination=None,token="test-phone-123456789"):
    data={"name":"Test "+role,"email":email,"password":PW,"role":role,"via":via}
    if role=="business":
        data.update(firebase_token=token,business={"title":"Test shop","category":"Local shop","destinationId":destination,"location":"Indore"})
    r=c.post(P+"/auth/register",json=data)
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
        reg(creator,"creator","creator@example.test");reg(other,"business","business@example.test",destination=d["id"])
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
        assert len(other.get(P+"/records").json())==1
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

def test_business_mobile_destination_and_catalogue(instance):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    with client(app) as b,client(app) as duplicate:
        raw={"name":"Owner","email":"hotel@example.test","password":PW,"role":"business",
             "business":{"title":"Hotel sample","category":"Hotel","destinationId":d["id"],"location":"Indore"}}
        assert b.post(P+"/auth/register",json=raw).status_code==422
        assert b.post(P+"/auth/register",json={**raw,"firebase_token":"invalid-token"}).status_code==401
        assert b.post(P+"/auth/register",json={**raw,"firebase_token":"test-phone-111111111","business":{**raw["business"],"destinationId":"missing"}}).status_code==422
        response=b.post(P+"/auth/register",json={**raw,"firebase_token":"test-phone-111111111"})
        assert response.status_code==201,response.text
        assert response.json()["phone_verified"] is True
        assert duplicate.post(P+"/auth/register",json={**raw,"email":"duplicate@example.test","firebase_token":"test-phone-111111111"}).status_code==409
        r=b.get(P+"/records").json()[0]
        assert r["data"]["category"]=="Hotel" and r["data"]["district"]=="Indore"
        row={"id":"room-1","name":"Deluxe room","price":"1500","unit":"per night","quantity":5,"capacity":2,"description":"AC","available":True}
        result=b.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"offers":[row]}})
        assert result.status_code==200,result.text
        r=result.json()
        assert r["data"]["offers"][0]["quantity"]==5
        assert b.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"offers":[{**row,"quantity":-1}]}}).status_code==422
        r=decision(b,r,"submit");r=decision(c,r,"approve");r=decision(c,r,"publish")
        pub=c.get(P+"/public/businesses/"+r["id"]).json()["data"]
        assert pub["offers"][0]["price"]=="1500" and "phone" not in pub and "firebase_token" not in pub
def test_phone_claim_validation():
    from backend.phone import verified_claims
    from fastapi import HTTPException
    valid={"uid":"test-uid","phone_number":"+919123456789","auth_time":now(),"firebase":{"sign_in_provider":"phone"}}
    assert verified_claims("some-test-token",lambda t:valid)==("test-uid","+919123456789")
    for claim in [{**valid,"auth_time":now()-601},{**valid,"firebase":{"sign_in_provider":"password"}},{**valid,"phone_number":"+12025550100"}]:
        with pytest.raises(HTTPException): verified_claims("some-test-token",lambda t:claim)

def test_admin_users_catalog_settings_and_seo(instance):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    with client(app) as visitor:
        u=reg(visitor,"traveler","suspend@example.test")
        assert visitor.get(P+"/admin/users").status_code==403
        assert c.put(P+"/admin/settings",json={"data":{"hero_ids":[d["id"]],"tagline":"New travel story"}}).status_code==200
        snap=visitor.get(P+"/catalog").json()
        assert snap["settings"]["tagline"]=="New travel story" and snap["records"][0]["id"]==d["id"]
        assert d["id"] in visitor.get("/sitemap.xml").text
        assert "Test destination" in visitor.get("/destinations/"+d["id"]+"/").text
        assert c.put(P+"/admin/users/"+u["id"],json={"suspended":True,"note":"Test moderation"}).status_code==200
        assert visitor.get(P+"/auth/me").status_code==401
        assert visitor.post(P+"/auth/login",json={"email":"suspend@example.test","password":PW}).status_code==403
        assert c.put(P+"/admin/users/"+u["id"],json={"suspended":False,"note":"Restored"}).status_code==200
        assert visitor.post(P+"/auth/login",json={"email":"suspend@example.test","password":PW}).status_code==200
        assert len(c.get(P+"/admin/operations").json())==3
def test_review_and_inquiry_permissions(instance):
    app,c=instance;login_admin(c);d=publish(c,dest(c))
    with client(app) as traveler,client(app) as owner,client(app) as unrelated:
        reg(traveler,"traveler","reviewer@example.test")
        reg(owner,"business","shop@example.test",destination=d["id"])
        reg(unrelated,"traveler","unrelated@example.test")
        r=owner.get(P+"/records").json()[0]
        r=decision(owner,r,"submit");r=decision(c,r,"approve");r=decision(c,r,"publish")
        msg=traveler.post(P+"/inquiries",json={"record_id":r["id"],"message":"Please share availability"})
        assert msg.status_code==201,msg.text
        id=msg.json()["id"]
        assert unrelated.get(P+"/inquiries").json()==[]
        assert unrelated.put(P+"/inquiries/"+id,json={"reply":"fake"}).status_code==404
        assert owner.put(P+"/inquiries/"+id,json={"reply":"Please visit our shop"}).status_code==200
        assert traveler.get(P+"/inquiries").json()[0]["reply"]=="Please visit our shop"
        review=traveler.post(P+"/reviews",json={"destination_id":d["id"],"rating":5,"body":"Lovely place"})
        assert review.status_code==201,review.text
        assert traveler.get(P+"/reviews/"+d["id"]).json()==[]
        assert c.put(P+"/admin/reviews/"+review.json()["id"],json={"approved":True}).status_code==200
        assert unrelated.get(P+"/reviews/"+d["id"]).json()[0]["rating"]==5
def test_email_token_lifecycle(instance,monkeypatch):
    from backend import mailer
    app,c=instance; captured={}
    monkeypatch.setattr(mailer,"enabled",lambda:True)
    def send(to,kind,token,origin): captured[kind]=token;return True
    monkeypatch.setattr(mailer,"send_link",send)
    reg(c,"traveler","email@example.test")
    assert c.post(P+"/auth/request-email-verification").status_code==200
    assert c.post(P+"/auth/verify-email",json={"token":captured["verify"]}).status_code==200
    assert c.get(P+"/auth/me").json()["email_verified"]
    assert c.post(P+"/auth/verify-email",json={"token":captured["verify"]}).status_code==400
    assert c.post(P+"/auth/forgot-password",json={"email":"email@example.test"}).status_code==200
    assert c.post(P+"/auth/reset-password",json={"token":captured["reset"],"password":"New-test-password-123"}).status_code==200
    assert c.get(P+"/auth/me").status_code==401
    assert c.post(P+"/auth/login",json={"email":"email@example.test","password":"New-test-password-123"}).status_code==200

def test_bulk_draft_validation_and_admin_mfa(instance):
    import pyotp
    from backend.api import AdminMFA
    from backend.mfa import encrypt
    app,c=instance;u=login_admin(c)
    data={"title":"Bulk place","hindi":"स्थान","district":"Indore","category":"Nature","latitude":22.4,"longitude":75.7,"description":"Example","source":"https://example.org/"}
    bad=c.post(P+"/admin/bulk-destinations",json={"rows":[data,{**data,"latitude":200}]})
    assert bad.status_code==422 and c.get(P+"/records").json()==[]
    result=c.post(P+"/admin/bulk-destinations",json={"rows":[data]})
    assert result.status_code==201,result.text
    assert c.get(P+"/catalog").json()["records"]==[]
    key=pyotp.random_base32()
    with app.state.factory() as db:
        db.add(AdminMFA(account_id=u["id"],encrypted_secret=encrypt("test-secret-123456789012345678901234",key),last_counter=-1));db.commit()
    c.post(P+"/auth/logout")
    assert c.post(P+"/auth/login",json={"email":"admin@example.test","password":PW}).status_code==401
    code=pyotp.TOTP(key).now()
    assert c.post(P+"/auth/login",json={"email":"admin@example.test","password":PW,"otp":code}).status_code==200
    c.post(P+"/auth/logout")
    assert c.post(P+"/auth/login",json={"email":"admin@example.test","password":PW,"otp":code}).status_code==401
def test_scheduled_ads(instance):
    app,c=instance;login_admin(c)
    r=publish(c,draft(c,"ads",{"title":"Local offer","advertiser":"Shop","category":"Homepage banner","source":"https://example.org/","start":"2020-01-01","end":"2099-12-31"}))
    assert c.get(P+"/public-ads").json()[0]["id"]==r["id"]
    assert c.get(P+"/catalog").json()["records"]==[]
    assert c.get(P+"/public-ads?placement=Creator%20feed").json()==[]

def test_follow_and_place_suggestions(instance):
    app,c=instance;login_admin(c)
    creator=publish(c,draft(c,"creators",{"title":"Test creator","category":"Travel"}))
    with client(app) as traveler:
        reg(traveler,"traveler","following@example.test")
        assert traveler.put(P+"/following/"+creator["id"],json={"following":True}).status_code==200
        assert traveler.put(P+"/following/"+creator["id"],json={"following":True}).status_code==200
        assert traveler.get(P+"/creators/"+creator["id"]+"/followers").json()["count"]==1
        assert traveler.get(P+"/following").json()[0]["id"]==creator["id"]
        assert traveler.put(P+"/following/"+creator["id"],json={"following":False}).status_code==200
        assert traveler.get(P+"/following").json()==[]
        s=traveler.post(P+"/suggestions",json={"title":"A village","district":"Indore","location":"MP","description":"A local discovery","source":"https://example.org/"})
        assert s.status_code==201,s.text
        id=s.json()["id"]
        assert traveler.get(P+"/admin/suggestions").status_code==403
        assert c.put(P+"/admin/suggestions/"+id,json={"status":"accepted","note":"Research source"}).status_code==200
        assert traveler.get(P+"/suggestions").json()[0]["status"]=="accepted"
        assert c.get(P+"/public/destinations").json()==[]
def test_offer_photos_and_availability():
    from backend.business import offers
    from fastapi import HTTPException
    r={"id":"room","name":"Room","price":"1000","unit":"per night","variant":"Deluxe","image":"https://example.org/room.jpg","credit":"Owner","license":"Original work","available_from":"2027-01-01","available_until":"2027-02-01"}
    assert offers([r])[0]["variant"]=="Deluxe"
    for bad in [{**r,"license":""},{**r,"image":"javascript:alert(1)"},{**r,"available_until":"2026-12-01"}]:
        with pytest.raises(HTTPException): offers([bad])
