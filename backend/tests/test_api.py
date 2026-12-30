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
def instance(tmp_path,monkeypatch,request):
    if not request.node.name.startswith("test_onboarding_"):
        from backend import onboarding
        monkeypatch.setattr(onboarding,"due",lambda db,r:False)  # Legacy flow regression fixture; real fee tests below.
    url=os.getenv("TEST_DATABASE_URL") or "sqlite:///"+str(tmp_path/"test.db")
    if not (make_url(url).database or "").endswith(("_test","test.db")):
        raise RuntimeError("Refuse destructive tests outside dedicated test database")
    auth_time=now()
    def fake_phone(token):
        from fastapi import HTTPException
        if not token.startswith("test-phone-"): raise HTTPException(401,"Invalid token")
        suffix=token.removeprefix("test-phone-")
        if not suffix.isdigit() or len(suffix)!=9: raise HTTPException(401,"Invalid token")
        return {"uid":token,"phone_number":"+919"+suffix,"auth_time":auth_time,"firebase":{"sign_in_provider":"phone"}}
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
        mobiles={"simple-owner@example.test":"9333333333","other-owner@example.test":"9666666666",
                 "test-unverified-hotel@example.test":"9444444444","v1114-owner@example.test":"9777777777",
                 "v1114-stranger@example.test":"9888888888"}
        data.update(firebase_token=token,mobile="9"+token.removeprefix("test-phone-") if token else mobiles.get(email,"9999999999"),business={"title":"Test shop","category":"Local shop","destinationId":destination,"location":"Indore"})
    r=c.post(P+"/auth/register",json=data)
    assert r.status_code==201,r.text
    return r.json()
def login_admin(c):
    r=c.post(P+"/auth/admin/login",json={"email":"admin@example.test","password":PW})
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
    child=draft(c,"attractions",{"title":"Trail","category":"Nature","destinationId":r["id"],"source":"https://example.org/source"})
    assert child["published"] and child["status"]=="approved"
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
    assert c.post(P+"/auth/admin/login",json={"email":"admin@example.test","password":PW}).status_code==401
    code=pyotp.TOTP(key).now()
    assert c.post(P+"/auth/admin/login",json={"email":"admin@example.test","password":PW,"otp":code}).status_code==200
    c.post(P+"/auth/logout")
    assert c.post(P+"/auth/admin/login",json={"email":"admin@example.test","password":PW,"otp":code}).status_code==401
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

def bookable_hotel(c,owner):
    d=publish(c,dest(c))
    reg(owner,"business","hotel-v11@example.test",destination=d["id"])
    r=owner.get(P+"/records").json()[0]
    entry={"id":"room-deluxe","name":"Deluxe room","price":"1250.50","unit":"per night","quantity":2,"capacity":2,"description":"Room","bookable":True,"available":True}
    response=owner.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"category":"Hotel","offers":[entry]}})
    assert response.status_code==200,response.text
    r=response.json();r=decision(owner,r,"submit");r=decision(c,r,"approve");return decision(c,r,"publish")
def booking_payload(r,method="onsite",quantity=1,request_id=None):
    from backend.commerce import today
    from datetime import timedelta
    start=today()+timedelta(days=2);end=start+timedelta(days=2)
    return {"record_id":r["id"],"offer_id":"room-deluxe","start":str(start),"end":str(end),"quantity":quantity,"guests":quantity*2,"method":method,"request_id":request_id or secrets.token_hex(16),"expected_amount":250100*quantity}
def test_booking_calendar_price_idempotency_and_privacy(instance):
    app,c=instance;login_admin(c)
    with client(app) as owner,client(app) as traveler,client(app) as stranger:
        r=bookable_hotel(c,owner)
        reg(traveler,"traveler","booker@example.test");reg(stranger,"traveler","stranger@example.test")
        payload=booking_payload(r,quantity=2)
        assert traveler.post(P+"/bookings",json={**payload,"expected_amount":100}).status_code==409
        result=traveler.post(P+"/bookings",json=payload);assert result.status_code==201,result.text
        o=result.json();assert o["amount"]==500200 and o["status"]=="confirmed"
        assert traveler.post(P+"/bookings",json=payload).json()["id"]==o["id"]
        assert stranger.post(P+"/bookings",json=booking_payload(r)).status_code==409
        assert stranger.get(P+"/orders").json()==[]
        assert stranger.post(P+"/orders/"+o["id"]+"/action",json={"action":"cancel"}).status_code==404
        q={"start":payload["start"],"end":payload["end"]}
        assert traveler.get(P+"/availability/"+r["id"]+"/room-deluxe",params=q).json()["days"][0]["remaining"]==0
        assert owner.get(P+"/notifications").json()["unread"]>=1
        assert owner.post(P+"/notifications/read").status_code==200
        assert owner.get(P+"/notifications").json()["unread"]==0
        assert traveler.post(P+"/auth/delete-account",json={"password":PW,"confirmation":"DELETE"}).status_code==409
        assert traveler.post(P+"/orders/"+o["id"]+"/action",json={"action":"cancel"}).json()["status"]=="cancelled"
        assert traveler.get(P+"/availability/"+r["id"]+"/room-deluxe",params=q).json()["days"][0]["remaining"]==2
        assert traveler.post(P+"/auth/delete-account",json={"password":"wrong","confirmation":"DELETE"}).status_code==401
        assert traveler.post(P+"/auth/delete-account",json={"password":PW,"confirmation":"DELETE"}).status_code==200
        assert traveler.get(P+"/auth/me").status_code==401
        assert traveler.post(P+"/auth/login",json={"email":"booker@example.test","password":PW}).status_code==401
        assert len(c.get(P+"/admin/orders").json())==1
def test_gateway_captured_payment_and_verified_refund(instance,monkeypatch):
    from backend import gateway
    app,c=instance;login_admin(c)
    with client(app) as owner,client(app) as traveler:
        r=bookable_hotel(c,owner);reg(traveler,"traveler","online@example.test")
        payload=booking_payload(r,"online")
        monkeypatch.setattr(gateway,"credentials",lambda scope:None)
        assert traveler.post(P+"/bookings",json=payload).status_code==503
        monkeypatch.setattr(gateway,"credentials",lambda scope:("rzp_test_example","secret"))
        status={"value":"created","refund":False,"amount":None}
        def ensure(scope,row,origin,create=False):
            assert scope==r["id"]
            if not create and not row.provider_id:return None
            return {"id":"plink_test123","reference_id":row.id,"amount":status["amount"] if status["amount"] is not None else row.amount,"currency":"INR","short_url":"https://rzp.io/i/test","status":status["value"],"amount_paid":row.amount if status["value"]=="paid" else 0,"payments":[{"payment_id":"pay_test123","status":"captured","amount":row.amount}] if status["value"]=="paid" else []}
        monkeypatch.setattr(gateway,"ensure",ensure)
        monkeypatch.setattr(gateway,"refund_confirmed",lambda scope,row:status["refund"])
        o=traveler.post(P+"/bookings",json=payload).json()
        path=P+"/orders/"+o["id"]+"/action"
        assert o["status"]=="payment_pending"
        assert traveler.post(path,json={"action":"complete"}).status_code==409
        status["amount"]=1
        assert traveler.post(path,json={"action":"pay"}).status_code==409
        status["amount"]=None
        assert traveler.post(path,json={"action":"pay"}).json()["payment_url"]=="https://rzp.io/i/test"
        status["value"]="paid"
        assert traveler.post(path,json={"action":"refresh"}).json()["status"]=="paid"
        assert traveler.post(path,json={"action":"cancel"}).json()["status"]=="refund_required"
        assert traveler.post(path,json={"action":"refresh"}).json()["status"]=="refund_required"
        status["refund"]=True
        assert traveler.post(path,json={"action":"refresh"}).json()["status"]=="refunded"
def test_invoice_moderation_policy_and_ad_config(instance,monkeypatch):
    from backend import gateway
    app,c=instance;login_admin(c)
    with client(app) as buyer:
        u=reg(buyer,"traveler","advertiser@example.test")
        ad=draft(c,"ads",{"title":"Paid local ad","advertiser":"Example shop","category":"Homepage banner","source":"https://example.org/"})
        monkeypatch.setattr(gateway,"credentials",lambda scope:("rzp_test_example","secret"))
        bill=c.post(P+"/admin/ad-bills",json={"record_id":ad["id"],"buyer_id":u["id"],"amount":45000,"note":"Seven day local advertisement"})
        assert bill.status_code==201,bill.text
        o=bill.json()
        ad=decision(c,ad,"submit");ad=decision(c,ad,"approve")
        assert c.post(P+"/records/"+ad["id"]+"/decision",json={"version":ad["version"],"action":"publish"}).status_code==409
        def ensure(scope,row,origin,create=False):
            assert scope=="platform"
            return {"id":"plink_invoice123","reference_id":row.id,"amount":row.amount,"currency":"INR","short_url":"https://rzp.io/i/invoice","status":"paid","amount_paid":row.amount,"payments":[{"payment_id":"pay_invoice123","status":"captured","amount":row.amount}]}
        monkeypatch.setattr(gateway,"ensure",ensure)
        assert buyer.post(P+"/orders/"+o["id"]+"/action",json={"action":"pay"}).json()["status"]=="paid"
        ad=decision(c,ad,"publish")
        assert c.get(P+"/public-ads").json()[0]["id"]==ad["id"]
        assert buyer.post(P+"/orders/"+o["id"]+"/action",json={"action":"cancel"}).json()["status"]=="refund_required"
        assert c.get(P+"/public-ads").json()==[]
        assert c.put(P+"/admin/settings",json={"data":{"operator_name":"Example operator","operator_address":"Indore","contact_email":"support@example.test"}}).status_code==200
        assert "Example operator" in c.get("/privacy.html").text
        assert "Cancellation and refunds" in c.get("/terms.html").text
        monkeypatch.setenv("ADSENSE_PUBLISHER","pub-1234567890123456")
        monkeypatch.setenv("ADSENSE_SLOT","1234567890")
        monkeypatch.setenv("ADSENSE_ENABLED","1")
        monkeypatch.setenv("ADSENSE_CMP_READY","0")
        assert c.get(P+"/public-ad-config").json()["enabled"] is False
        assert "pub-1234567890123456" in c.get("/ads.txt").text

def test_inventory_override_and_concurrent_reservations(instance):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    app,c=instance;login_admin(c)
    with client(app) as owner,client(app) as first,client(app) as second:
        r=bookable_hotel(c,owner)
        reg(first,"traveler","first@example.test");reg(second,"traveler","second@example.test")
        x=booking_payload(r,quantity=2);q={"start":x["start"],"end":x["end"]}
        path=P+"/inventory/"+r["id"]+"/room-deluxe"
        assert first.put(path,json={**q,"quantity":1}).status_code==404
        assert owner.put(path,json={**q,"quantity":1}).status_code==200
        assert first.post(P+"/bookings",json=x).status_code==409
        assert owner.put(path,json={**q,"quantity":None}).status_code==200
        barrier=Barrier(2)
        def reserve(c,payload):
            barrier.wait(timeout=10)
            return c.post(P+"/bookings",json=payload)
        with ThreadPoolExecutor(2) as pool:
            a=pool.submit(reserve,first,x);b=pool.submit(reserve,second,booking_payload(r,quantity=2))
            results=[a.result(timeout=20),b.result(timeout=20)]
        assert sorted(z.status_code for z in results)==[201,409],[z.text for z in results]
        assert owner.put(path,json={**q,"quantity":1}).status_code==409
        assert owner.get(path,params=q).json()["days"][0]["reserved"]==2

def test_trust_pages_support_and_consent(instance,monkeypatch):
    from backend import legal
    from backend.api import PolicyAcceptance
    app,c=instance
    assert len(legal.PAGES)==14
    for path in legal.paths():
        r=c.get(path)
        assert r.status_code==200 and "About, support and policies" in r.text,path
        assert path in c.get("/sitemap.xml").text
    html=c.get("/privacy.html").text
    assert "web beacons" in html and "myadcenter.google.com" in html and "partner-sites" in html
    assert "support-form" in c.get("/contact.html").text
    assert "data-disable-ads" in c.get("/cookies.html").text
    with client(app) as guest:
        assert guest.get(P+"/admin/support").status_code==401
        payload={"email":"visitor@example.test","topic":"Destination correction","message":"Please review the destination page.","consent":False}
        assert guest.post(P+"/support",json=payload).status_code==422
        payload["consent"]=True
        ticket=guest.post(P+"/support",json=payload)
        assert ticket.status_code==201,ticket.text
        id=ticket.json()["id"]
        bad={"name":"Policy test","email":"policy@example.test","password":PW,"role":"traveler","policy_version":"wrong"}
        assert guest.post(P+"/auth/register",json=bad).status_code==422
        good=guest.post(P+"/auth/register",json={**bad,"policy_version":legal.VERSION})
        assert good.status_code==201,good.text
        with app.state.factory() as db:
            assert db.get(PolicyAcceptance,good.json()["id"]).version==legal.VERSION
        assert guest.get(P+"/admin/support").status_code==403
        assert guest.put(P+"/admin/support/"+id,json={"closed":True}).status_code==403
    login_admin(c)
    assert c.get(P+"/admin/support").json()[0]["id"]==id
    assert c.put(P+"/admin/support/"+id,json={"closed":True}).status_code==200
    assert c.get(P+"/admin/support").json()==[]
    assert c.get(P+"/admin/support?status=closed").json()[0]["id"]==id
    assert c.get(P+"/admin/ad-readiness").json()["trust_pages"]==14
    monkeypatch.setenv("ADSENSE_PUBLISHER","pub-1234567890123456")
    monkeypatch.setenv("ADSENSE_SLOT","1234567890")
    monkeypatch.setenv("ADSENSE_ENABLED","1")
    monkeypatch.setenv("ADSENSE_CMP_READY","1")
    monkeypatch.setenv("ADSENSE_SITE_APPROVED","0")
    assert c.get(P+"/public-ad-config").json()["enabled"] is False


def test_publish_untouched_starter_catalog(instance):
    from backend.starter_publish import publish_starter,source_rows,starter_fields
    from backend.api import Record,Audit
    from sqlalchemy import select,func
    app,c=instance
    with app.state.factory() as db:
        actor=db.scalar(select(Account).where(Account.role=="admin"))
        for kind,rows in source_rows().items():
            for row in rows:
                db.add(Record(id=row["id"],kind=kind,owner_id=None,status="draft",version=1,draft=starter_fields(kind,row),published=None,updated=now(),review_note="Imported starter"))
        db.commit()
        counts=publish_starter(db,actor,show=lambda _:None)
        assert sum(counts.values())==99
        assert db.scalar(select(func.count()).select_from(Record).where(Record.published.is_not(None)))==0
        counts=publish_starter(db,actor,commit=True,show=lambda _:None)
        assert counts["destinations"]==12 and counts["gallery"]==21 and sum(counts.values())==99
        assert db.get(Record,"kalakund-photo-1").published is None
        assert db.scalar(select(func.count()).select_from(Audit))==99*3
        assert publish_starter(db,actor,commit=True,show=lambda _:None)=={}
    data=c.get(P+"/catalog").json()
    assert len(data["records"])==99
    assert sum(r["kind"]=="destinations" for r in data["records"])==12


def test_district_catalog_release(instance):
    from backend.district_catalog import catalog,import_catalog,validate_manifest
    from backend.starter_publish import source_rows,starter_fields,publish_starter
    from backend.api import Record,Audit
    from sqlalchemy import select,func
    app,c=instance
    raw=validate_manifest(catalog())
    assert len(raw["records"]["destinations"])==118
    assert len(raw["records"]["attractions"])==144
    assert len(raw["records"]["knowledge"])==90
    with app.state.factory() as db:
        actor=db.scalar(select(Account).where(Account.role=="admin"))
        for kind,rows in source_rows().items():
            for row in rows:
                db.add(Record(id=row["id"],kind=kind,owner_id=None,status="draft",version=1,draft=starter_fields(kind,row),published=None,updated=now(),review_note="Imported starter"))
        db.commit()
        publish_starter(db,actor,commit=True,show=lambda _:None)
        existing=dict(db.get(Record,"maheshwar").published)
        counts,_=import_catalog(db,actor,show=lambda _:None)
        assert sum(counts.values())==352
        assert db.get(Record,"makdai") is None
        counts,_=import_catalog(db,actor,commit=True,show=lambda _:None)
        assert counts=={"destinations":110,"attractions":144,"knowledge":90,"destinations_review_drafts":8}
        assert db.get(Record,"choral-waterfall").published is None
        assert db.get(Record,"choral-waterfall").status=="draft"
        assert db.get(Record,"mohadi-waterfall").published["latitude"] is None
        assert db.get(Record,"maheshwar").published==existing
        assert db.get(Record,"makdai").published["coordinate_source"].startswith("https://")
        assert db.get(Record,"makdai-site-1").published_destination_id=="makdai"
        assert not db.get(Record,"makdai").published.get("image")
        assert import_catalog(db,actor,commit=True,show=lambda _:None)[0]=={}
    rows=c.get(P+"/catalog").json()["records"]
    destinations=[r for r in rows if r["kind"]=="destinations"]
    assert len(destinations)==122 and {r["data"]["district"] for r in destinations}==set(raw["districts"])
    assert "Makdai" in c.get("/destinations/makdai/").text
    assert "Location reference" in c.get("/destinations/makdai/").text
    assert "/destinations/makdai/" in c.get("/sitemap.xml").text
    assert "/destinations/choral-waterfall/" not in c.get("/sitemap.xml").text
    assert c.get("/destinations/choral-waterfall/").status_code==404
    page=c.get("/destinations/kheoni-wildlife-sanctuary/").text
    assert "jungle safari near Indore" in page and "खिवनी" in page and "More places to visit near Indore" in page


def test_district_photo_license_and_identity():
    from backend.district_photos import license_info,match_candidate,manifest,SkipPhoto,optimize,file_info,allowed_media
    m=manifest()
    assert len(m["places"])==118
    assert allowed_media("https://thumb.wikimedia.org/example.jpg")
    assert allowed_media("https://upload.wikimedia.org/example.jpg")
    assert not allowed_media("https://upload.wikimedia.org.example.com/example.jpg")
    assert sum(bool(p["files"]) for p in m["places"])==51
    md={"LicenseShortName":{"value":"CC BY-SA 4.0"},"LicenseUrl":{"value":"https://creativecommons.org/licenses/by-sa/4.0"},"Artist":{"value":"<a href='https://commons.wikimedia.org/wiki/User:Photographer'>Photographer</a>"},"ImageDescription":{"value":"The Gupteshwar Shiva temple at Charuwa, Harda."}}
    assert license_info(md)==("Photographer","CC BY-SA 4.0","https://creativecommons.org/licenses/by-sa/4.0/")
    assert match_candidate("File:Charuwa temple.jpg",md,["gupteshwar","charuwa|charua"])
    assert not match_candidate("File:Charuwa map.png",md,["gupteshwar","charuwa"])
    assert not match_candidate("File:Gupteshwar temple Jabalpur.jpg",{"ImageDescription":{"value":"Jabalpur"}},["gupteshwar","charuwa"])
    for bad in ["CC BY-NC 4.0","CC BY-ND 4.0","Unknown"]:
        with pytest.raises(SkipPhoto):
            license_info({**md,"LicenseShortName":{"value":bad}})
    with pytest.raises(SkipPhoto):
        license_info({**md,"LicenseUrl":{"value":"https://example.com/license"}})
    with pytest.raises(SkipPhoto):
        license_info({**md,"Artist":{"value":""}})
    with pytest.raises(SkipPhoto):
        license_info({**md,"Restrictions":{"value":"personality rights"}})
    b=io.BytesIO();Image.new("RGB",(1600,1000),"#123456").save(b,"PNG")
    result=optimize(b.getvalue())
    with Image.open(io.BytesIO(result)) as im:
        assert im.format=="JPEG" and max(im.size)==1440

def test_district_photo_import_preserves_catalog(instance):
    from backend.district_catalog import catalog
    from backend.district_photos import manifest,publish,eligible,optimize
    from backend.api import Record,Media,Audit,validate_data
    from sqlalchemy import select,func
    app,c=instance
    item=next(p for p in manifest()["places"] if p["id"]=="makdai")
    row=next(p for p in catalog()["records"]["destinations"] if p["id"]=="makdai")
    b=io.BytesIO();Image.new("RGB",(640,480),"#225544").save(b,"JPEG")
    image=optimize(b.getvalue())
    photo={"file":"File:Makdai fort.jpg","caption":"Makdai Fort","credit":"Test author","license":"CC BY-SA 4.0","license_url":"https://creativecommons.org/licenses/by-sa/4.0/","source":"https://commons.wikimedia.org/wiki/File:Makdai_fort.jpg","content":image,"candidate":False}
    with app.state.factory() as db:
        actor=db.scalar(select(Account).where(Account.role=="admin"))
        original=validate_data("destinations",{k:v for k,v in row.items() if k!="id"},db,actor,True)
        db.add(Record(id="makdai",kind="destinations",owner_id=None,status="approved",version=4,draft=original,published=original,updated=now(),review_note="Existing editorial review"))
        db.commit()
        r=db.get(Record,"makdai")
        assert eligible(r,item)
        r.draft={**original,"description":"Admin has an unpublished edit"}
        db.commit()
        assert publish(db,actor,{"makdai":(item,[photo])},show=lambda _:None)=={}
        assert db.scalar(select(func.count()).select_from(Media))==0
        r.draft=original;db.commit()
        assert publish(db,actor,{"makdai":(item,[photo])},show=lambda _:None)=={"covers":1,"gallery":1}
        r=db.get(Record,"makdai")
        assert r.published["source"]==original["source"]
        assert r.published["description"]==original["description"]
        assert r.published["photo_source"]==photo["source"]
        assert r.published["photo_license_url"]==photo["license_url"]
        assert r.published_media_id==r.published["mediaId"] and r.version==5
        mid=r.published_media_id
        assert db.get(Media,mid).content==image
        assert db.scalar(select(func.count()).select_from(Record).where(Record.kind=="gallery"))==1
        assert publish(db,actor,{"makdai":(item,[photo])},show=lambda _:None)=={}
        assert db.scalar(select(func.count()).select_from(Media))==1
    result=c.get(P+"/public/destinations/makdai").json()["data"]
    assert result["image"]==P+"/media/"+mid
    assert c.get(result["image"]).headers["content-type"]=="image/jpeg"
    html=c.get("/destinations/makdai/").text
    assert photo["source"] in html and photo["license_url"] in html


def entry_payload(title="Community waterfall"):
    import base64
    imgs=[]
    for color in ("#336644","#bb8844"):
        b=io.BytesIO();Image.new("RGB",(420,300),color).save(b,"JPEG");imgs.append(base64.b64encode(b.getvalue()).decode())
    return {"place":{"title":title,"hindi":"स्थानीय जलप्रपात","city":"Sirali","district":"Harda","category":"Nature","location":"Public village approach","latitude":22.15,"longitude":77.06,
        "description":"A scenic public viewpoint visited by the local contributor.","visit_tip":"Check local access before travel.","source":"https://example.org/place"},
        "visited_on":"2025-01-01","contact_name":"Private test contact","contact_email":"private-entry@example.test","contact_phone":"9876543210","public_credit":"Local explorer","firsthand":True,"rights":True,"privacy":True,"photos":imgs}

def test_full_place_entry_review_and_publication(instance):
    from backend.api import SuggestionDetails,Media,Record
    app,c=instance;login_admin(c)
    payload=entry_payload()
    with client(app) as guest,client(app) as traveler,client(app) as other:
        assert guest.get(P+"/suggestions").status_code==401
        reg(traveler,"traveler","entry-author@example.test")
        reg(other,"traveler","entry-other@example.test")
        assert traveler.post(P+"/entries",json={**payload,"rights":False}).status_code==422
        assert traveler.post(P+"/entries",json={**payload,"photos":["not a valid photograph"]}).status_code==422
        s=traveler.post(P+"/entries",json=payload)
        assert s.status_code==201,s.text
        id=s.json()["id"];rid="entry-"+id
        assert traveler.get(P+"/suggestions").json()[0]["entry"] is True
        assert other.get(P+"/suggestions").json()==[]
        assert traveler.get(P+"/admin/entries/"+id).status_code==403
        assert traveler.put(P+"/admin/entries/"+id,json={"status":"rejected","note":"Test"}).status_code==403
        detail=c.get(P+"/admin/entries/"+id).json()
        assert detail["contact_email"]==payload["contact_email"]
        assert detail["contact_phone"]=="+919876543210"
        assert detail["place"]["city"]=="Sirali"
        assert len(detail["photos"])==2
        cover,unused=detail["photos"]
        assert guest.get(cover["url"]).status_code!=200
        assert other.get(cover["url"]).status_code!=200
        assert traveler.get(cover["url"]).status_code==200
        assert c.get(cover["url"]).status_code==200
        assert guest.get(P+"/public/destinations/"+rid).status_code==404
        assert guest.get(P+"/catalog").json()["records"]==[]
        assert c.get(P+"/admin/metrics").json()["pending_entries"]==1
        assert c.get(P+"/admin/suggestions?status=review").json()[0]["id"]==id
        assert c.put(P+"/admin/suggestions/"+id,json={"status":"accepted","note":"Legacy attempt"}).status_code==409
        decision={"status":"published","note":"Reviewed location, photo and public access.","place":payload["place"],"photo_ids":[cover["id"]],"cover_id":cover["id"],"verified":True}
        assert c.put(P+"/admin/entries/"+id,json={**decision,"verified":False}).status_code==422
        assert c.put(P+"/admin/entries/"+id,json={**decision,"cover_id":unused["id"]}).status_code==422
        assert c.put(P+"/admin/entries/"+id,json={**decision,"place":{**payload["place"],"description":"Contact "+payload["contact_email"]+" for private information."}}).status_code==422
        result=c.put(P+"/admin/entries/"+id,json=decision)
        assert result.status_code==200,result.text
        assert result.json()["destination_id"]==rid
        assert c.put(P+"/admin/entries/"+id,json=decision).status_code==409
        assert c.get(P+"/admin/metrics").json()["pending_entries"]==0
        assert c.get(P+"/admin/suggestions?status=review").json()==[]
        public=guest.get(P+"/catalog").json()["records"]
        assert len(public)==2
        d=next(r["data"] for r in public if r["kind"]=="destinations")
        assert d["city"]=="Sirali" and d["image"]==cover["url"] and d["credit"]=="Local explorer"
        assert payload["contact_email"] not in str(public) and payload["contact_name"] not in str(public) and payload["contact_phone"] not in str(public)
        assert guest.get(cover["url"]).headers["content-type"]=="image/jpeg"
        assert guest.get(unused["url"]).status_code==404
        assert rid in guest.get("/sitemap.xml").text
        guide=guest.get("/destinations/"+rid+"/").text
        assert "Community waterfall" in guide
        assert "Local explorer" not in guide and '<figcaption>' not in guide
        credits=guest.get("/guides/media-credits/")
        assert credits.status_code==200 and "Local explorer" in credits.text
        assert cover["url"] in credits.text and unused["url"] not in credits.text
        assert "/guides/media-credits/" in guide
        assert "/guides/media-credits/" in guest.get("/sitemap.xml").text
        assert traveler.get(P+"/suggestions").json()[0]["published_id"]==rid
        assert traveler.get(P+"/notifications").json()["unread"]>=1
        assert traveler.post(P+"/entries",json=payload).status_code==409
        second=traveler.post(P+"/entries",json=entry_payload("Another public viewpoint"))
        assert second.status_code==201,second.text
        sid=second.json()["id"]
        rejected_photos=c.get(P+"/admin/entries/"+sid).json()["photos"]
        assert c.put(P+"/admin/entries/"+sid,json={"status":"rejected","note":"Unable to verify this location."}).status_code==200
        assert all(c.get(ph["url"]).status_code==404 for ph in rejected_photos)
        assert traveler.post(P+"/auth/delete-account",json={"password":PW,"confirmation":"DELETE"}).status_code==200
        with app.state.factory() as db:
            assert db.get(SuggestionDetails,id) is None
            assert db.get(SuggestionDetails,sid) is None
            assert db.get(Media,cover["id"]) is not None
            assert db.get(Record,rid).published is not None
        assert guest.get(cover["url"]).status_code==200

def test_entry_input_and_district_master():
    import json
    from pathlib import Path
    from backend.entries import DISTRICTS,place_data,PlaceInput,image_bytes
    from fastapi import HTTPException
    root=Path(__file__).resolve().parents[2]
    field=next(x for x in (root/"entry-fields.mjs").read_text().splitlines() if x.startswith("export const districts="))
    assert set(json.loads(field.split("=",1)[1].rstrip(";")))==DISTRICTS and len(DISTRICTS)==55
    data=entry_payload()["place"]
    for bad in [{**data,"district":"Not a district"},{**data,"latitude":0},{**data,"longitude":float("nan")},{**data,"source":"http://example.org"}]:
        with pytest.raises(HTTPException): place_data(PlaceInput(**bad))
    assert len(image_bytes(entry_payload()["photos"][0]))>0

def test_separate_admin_and_traveler_login(instance):
    app,c=instance
    assert c.post(P+"/auth/login",json={"email":"admin@example.test","password":PW}).status_code==401
    login_admin(c)
    with client(app) as guest:
        reg(guest,"traveler","normal-user@example.test")
        guest.post(P+"/auth/logout")
        assert guest.post(P+"/auth/admin/login",json={"email":"normal-user@example.test","password":PW}).status_code==401
        assert guest.get(P+"/auth/me").status_code==401
        assert guest.post(P+"/auth/login",json={"email":"normal-user@example.test","password":PW}).status_code==200

def test_guest_and_optional_traveler_entry(instance):
    from backend.api import GUEST_ENTRY_ID, PolicyAcceptance
    from backend import legal
    from sqlalchemy import select
    app,c=instance;login_admin(c)
    with client(app) as guest,client(app) as other:
        p=entry_payload("Guest viewpoint")
        result=guest.post(P+"/entries",json=p)
        assert result.status_code==201,result.text
        assert result.json()["account_created"] is False
        sid=result.json()["id"]
        assert guest.get(P+"/auth/me").status_code==401
        assert c.get(P+"/admin/metrics").json()["accounts"]==0
        assert all(row["id"]!=GUEST_ENTRY_ID for row in c.get(P+"/admin/users").json())
        detail=c.get(P+"/admin/entries/"+sid).json()
        assert detail["guest"] is True
        assert guest.get(detail["photos"][0]["url"]).status_code!=200
        reg(other,"traveler","other-guest-test@example.test")
        assert other.get(detail["photos"][0]["url"]).status_code!=200
        assert guest.post(P+"/entries",json=p).status_code==409
        p2={**entry_payload("Account viewpoint"),"contact_email":"optional-entry@example.test","create_account":True,"password":PW,"policy_version":legal.VERSION}
        assert guest.post(P+"/entries",json={**p2,"rights":False}).status_code==422
        assert guest.get(P+"/auth/me").status_code==401
        with app.state.factory() as db:
            assert db.scalar(select(Account).where(Account.email==p2["contact_email"])) is None
        result=guest.post(P+"/entries",json=p2)
        assert result.status_code==201,result.text
        data=result.json()
        assert data["account_created"] and data["user"]["role"]=="traveler"
        assert guest.get(P+"/auth/me").json()["email"]==p2["contact_email"]
        assert [r["id"] for r in guest.get(P+"/suggestions").json()]==[data["id"]]
        with app.state.factory() as db:
            assert db.get(PolicyAcceptance,data["user"]["id"]).version==legal.VERSION
        assert c.get(P+"/admin/metrics").json()["accounts"]==2
        guest.post(P+"/auth/logout")
        # A pending place cannot be submitted twice through account fallback.
        assert guest.post(P+"/entries",json=p2).status_code==409
        # A different place must be accepted without authenticating the
        # existing account, changing its password, or creating another user.
        again={**p2,"password":"Different-password-123","place":{**p2["place"],"title":"Existing email guest discovery"}}
        fallback=guest.post(P+"/entries",json=again)
        assert fallback.status_code==201,fallback.text
        receipt=fallback.json()
        assert receipt["account_created"] is False and "user" not in receipt
        assert guest.get(P+"/auth/me").status_code==401
        assert c.get(P+"/admin/entries/"+receipt["id"]).json()["guest"] is True
        assert c.get(P+"/admin/metrics").json()["accounts"]==2
        assert guest.post(P+"/entries",json=again).status_code==409
        with app.state.factory() as db:
            original=db.get(Account,data["user"]["id"])
            assert PH.verify(PW,original.password) and not PH.verify(again["password"],original.password)
        assert guest.post(P+"/auth/login",json={"email":p2["contact_email"],"password":PW}).status_code==200
        assert [r["id"] for r in guest.get(P+"/suggestions").json()]==[data["id"]]
        signed_payload={**again,"create_account":False,"password":"","policy_version":""}
        assert guest.post(P+"/entries",json=signed_payload).status_code==409
        guest.post(P+"/auth/logout")
        assert c.put(P+"/admin/entries/"+sid,json={"status":"rejected","note":"Test guest review"}).status_code==200

def test_admin_business_review_independent_of_otp_policy(instance,monkeypatch):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    monkeypatch.setenv("FIREBASE_WEB_CONFIG","{}")
    with client(app) as b,client(app) as other:
        assert b.get(P+"/auth/phone-policy").json()=={"required":False,"configured":False}
        raw={"name":"Test business","email":"unverified-business@example.test","mobile":"9222222222","password":PW,"role":"business",
             "business":{"title":"Test private listing","category":"Hotel","destinationId":d["id"],"location":"Indore"}}
        assert other.post(P+"/auth/register",json={**raw,"email":"bad-proof@example.test","firebase_token":"invalid-token"}).status_code==401
        result=b.post(P+"/auth/register",json=raw)
        assert result.status_code==201,result.text
        assert result.json()["phone_verified"] is False and result.json()["business_phone_required"] is False
        r=b.get(P+"/records").json()[0]
        assert r["status"]=="draft"
        edited=b.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"title":"Updated private listing"}})
        assert edited.status_code==200,edited.text
        r=decision(b,edited.json(),"submit")
        assert b.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":"approve"}).status_code==403
        assert other.get(P+"/public/businesses/"+r["id"]).status_code==404
        r=decision(c,r,"approve")
        assert r["published"] is True
        assert other.get(P+"/public/businesses/"+r["id"]).status_code==200
        assert b.post(P+"/records/"+r["id"]+"/decision",json={"version":r["version"],"action":"publish"}).status_code==403
        r=decision(c,r,"publish")
        assert other.get(P+"/public/businesses/"+r["id"]).status_code==200
        assert b.get(P+"/auth/me").json()["phone_verified"] is False
        from backend.api import Audit,VerifiedPhone
        from sqlalchemy import select
        with app.state.factory() as db:
            assert db.get(VerifiedPhone,result.json()["id"]) is None
            assert len(list(db.scalars(select(Audit).where(Audit.record_id==r["id"],Audit.action=="manual_business_review"))))==1
        # Re-enable owner OTP enforcement; administrator review remains independent.
        r=b.put(P+"/records/"+r["id"],json={"version":r["version"],"data":r["data"]}).json()
        r=decision(b,r,"submit")
        monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","1")
        assert b.get(P+"/auth/me").json()["business_phone_required"] is True
        assert b.put(P+"/records/"+r["id"],json={"version":r["version"],"data":r["data"]}).status_code==403
        assert other.post(P+"/auth/register",json={**raw,"email":"second-unverified@example.test"}).status_code==422
        r=decision(c,r,"approve","Manual review of submitted business details")
        r=decision(c,r,"publish")
        assert other.get(P+"/public/businesses/"+r["id"]).status_code==200
        assert b.get(P+"/auth/me").json()["phone_verified"] is False
        with app.state.factory() as db:
            assert db.get(VerifiedPhone,result.json()["id"]) is None
            assert len(list(db.scalars(select(Audit).where(Audit.record_id==r["id"],Audit.action=="manual_business_review"))))==2
        verified=b.post(P+"/auth/verify-phone",json={"firebase_token":"test-phone-222222222"})
        assert verified.status_code==200,verified.text
        assert verified.json()["phone_verified"] is True

def test_simple_business_details_submission_and_photo_privacy(instance,monkeypatch):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    with client(app) as b,client(app) as other,client(app) as guest:
        reg(b,"business","simple-owner@example.test",destination=d["id"],token="")
        reg(other,"business","other-owner@example.test",destination=d["id"],token="")
        def upload(who,color):
            buf=io.BytesIO();Image.new("RGB",(320,240),color).save(buf,"PNG")
            res=who.post(P+"/media",content=buf.getvalue(),headers={"Content-Type":"image/png"})
            assert res.status_code==201,res.text
            return res.json()["id"]
        photos=[upload(b,"red"),upload(b,"green"),upload(b,"blue")]
        foreign=upload(other,"yellow")
        r=b.get(P+"/records").json()[0]
        payload={"version":r["version"],"title":"Hotel with photos","category":"Hotel","destinationId":d["id"],"location":"Main road","description":"Rooms and food","public_contact":"9876543210","hours":"24 hours","photo_ids":photos[:2],"photo_permission":True}
        route=P+"/business-listings/"+r["id"]
        assert other.put(route,json=payload).status_code==403
        assert b.put(route,json={**payload,"photo_permission":False}).status_code==422
        assert b.put(route,json={**payload,"photo_ids":[photos[0],foreign]}).status_code==422
        assert b.put(route,json={**payload,"photo_ids":[photos[0],photos[0]]}).status_code==422
        assert b.put(route,json={**payload,"public_contact":"+91 91 9876543210"}).status_code==422
        saved=b.put(route,json=payload)
        assert saved.status_code==200,saved.text
        r=saved.json();assert r["status"]=="review" and not r["published"]
        assert r["data"]["district"]=="Indore"
        assert r["data"]["public_contact"]=="+919876543210"
        assert r["data"]["mediaId"]==photos[0] and r["data"]["mediaIds"]==photos[:2]
        assert r["data"]["credit"]=="Submitted by Hotel with photos"
        assert b.put(route,json=payload).status_code==409
        for mid in photos[:2]:
            assert b.get(P+"/media/"+mid).status_code==200
            assert c.get(P+"/media/"+mid).status_code==200
            assert other.get(P+"/media/"+mid).status_code!=200
            assert guest.get(P+"/media/"+mid).status_code!=200
        monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","1")
        r=decision(c,r,"approve");r=decision(c,r,"publish")
        assert b.get(P+"/auth/me").json()["phone_verified"] is False
        verified=b.post(P+"/auth/verify-phone",json={"firebase_token":"test-phone-333333333"})
        assert verified.status_code==200,verified.text
        public=guest.get(P+"/public/businesses/"+r["id"]).json()["data"]
        assert public["image"]==P+"/media/"+photos[0]
        assert public["mediaIds"]==photos[:2]
        assert guest.get(P+"/media/"+photos[0]).status_code==200
        assert guest.get(P+"/media/"+photos[1]).status_code==200
        assert guest.get(P+"/media/"+photos[2]).status_code!=200
        replacement={**payload,"version":r["version"],"public_contact":"+91 98765 43210","photo_ids":[photos[2],photos[0]]}
        result=b.put(route,json=replacement)
        assert result.status_code==200,result.text
        r=result.json();assert r["status"]=="review" and r["published"]
        assert guest.get(P+"/media/"+photos[1]).status_code==200
        assert guest.get(P+"/media/"+photos[2]).status_code!=200
        r=decision(c,r,"approve");r=decision(c,r,"publish")
        assert guest.get(P+"/media/"+photos[2]).status_code==200
        assert guest.get(P+"/media/"+photos[1]).status_code!=200
        extra={k:v for k,v in replacement.items() if k!="version"}
        extra.update(title="Another local business",photo_ids=[],photo_permission=False)
        new=b.post(P+"/business-listings",json=extra)
        assert new.status_code==201,new.text
        assert new.json()["status"]=="review"
        assert new.json()["data"]["public_contact"]=="+919876543210"

def test_manual_business_publication_does_not_enable_unverified_bookings(instance,monkeypatch):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    with client(app) as b,client(app) as traveler:
        reg(b,"business","test-unverified-hotel@example.test",destination=d["id"],token="")
        reg(traveler,"traveler","test-hotel-traveler@example.test")
        r=b.get(P+"/records").json()[0]
        entry={"id":"room-deluxe","name":"Deluxe room","price":"1250.50","unit":"per night","quantity":2,"capacity":2,"description":"Room","bookable":True,"available":True}
        response=b.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"category":"Hotel","offers":[entry]}})
        assert response.status_code==200,response.text
        r=decision(b,response.json(),"submit")
        r=decision(c,r,"approve");r=decision(c,r,"publish")
        assert traveler.get(P+"/public/businesses/"+r["id"]).status_code==200
        payload=booking_payload(r)
        q={k:payload[k] for k in ("start","end")}
        assert traveler.get(P+"/availability/"+r["id"]+"/room-deluxe",params=q).status_code==403
        assert traveler.post(P+"/bookings",json=payload).status_code==403
        assert b.get(P+"/inventory/"+r["id"]+"/room-deluxe",params=q).status_code==403
        verified=b.post(P+"/auth/verify-phone",json={"firebase_token":"test-phone-444444444"})
        assert verified.status_code==200,verified.text
        assert traveler.get(P+"/availability/"+r["id"]+"/room-deluxe",params=q).status_code==200
        assert traveler.post(P+"/bookings",json=payload).status_code==201

def test_business_approval_publishes_and_catalogue_review_preserves_live_revision(instance,monkeypatch):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    with client(app) as owner,client(app) as stranger,client(app) as guest:
        reg(owner,"business","v1114-owner@example.test",destination=d["id"],token="")
        reg(stranger,"business","v1114-stranger@example.test",destination=d["id"],token="")
        r=owner.get(P+"/records").json()[0]
        rid=r["id"];path=P+"/business-listings/"+rid+"/catalogue"
        item={"id":"room-1","name":"Deluxe room","price":"1200","unit":"per night","quantity":2,"capacity":2,"available":True}
        assert guest.put(path,json={"version":r["version"],"offers":[item]}).status_code==401
        assert stranger.put(path,json={"version":r["version"],"offers":[item]}).status_code==403
        assert owner.put(path,json={"version":r["version"],"offers":[{**item,"quantity":-1}]}).status_code==422
        response=owner.put(path,json={"version":r["version"],"offers":[item]})
        assert response.status_code==200,response.text
        r=response.json();assert r["status"]=="draft"
        r=decision(owner,r,"submit")
        assert guest.get(P+"/public/businesses/"+rid).status_code==404
        r=decision(c,r,"approve","Manually checked listing")
        assert r["status"]=="approved" and r["published"]
        assert guest.get(P+"/public/businesses/"+rid).json()["booking_enabled"] is False
        assert decision(c,r,"publish")["version"]==r["version"]
        before=guest.get(P+"/public/businesses/"+rid).json()["data"]
        assert before["offers"][0]["price"]=="1200"
        response=owner.put(path,json={"version":r["version"],"offers":[{**item,"price":"1400"}]})
        assert response.status_code==200,response.text
        updated=response.json();assert updated["status"]=="review" and updated["published"]
        assert guest.get(P+"/public/businesses/"+rid).json()["data"]==before
        assert owner.put(path,json={"version":r["version"],"offers":[]}).status_code==409
        assert owner.post(P+"/records/"+rid+"/decision",json={"version":updated["version"],"action":"approve"}).status_code==403
        r=decision(c,updated,"approve")
        assert guest.get(P+"/public/businesses/"+rid).json()["data"]["offers"][0]["price"]=="1400"
        response=owner.put(path,json={"version":r["version"],"offers":[]})
        assert response.status_code==200,response.text
        r=decision(c,response.json(),"approve")
        assert guest.get(P+"/public/businesses/"+rid).json()["data"]["offers"]==[]
        # Previously approved but never published business can still be published once.
        from backend.api import Record
        with app.state.factory() as db:
            legacy=db.get(Record,rid);legacy.published=None;legacy.published_media_id=None;legacy.published_destination_id=None;db.commit()
        r=decision(c,r,"publish")
        assert r["published"] is True
        assert owner.get(P+"/auth/me").json()["phone_verified"] is False

@pytest.mark.parametrize("category,item_name,unit,quantity,capacity,dates_enabled",[
    ("Hotel","Deluxe room","per night",3,2,True),
    ("Restaurant","Poha plate","per plate",20,None,False),
    ("Handloom / saree shop","Maheshwari saree","per piece",5,None,False),
    ("Local guide","Heritage walking tour","per group",None,8,False),
    ("Taxi / cab","Local taxi","per day",2,4,True),
    ("Adventure activity","Guided nature walk","per person",None,12,False),
    ("Other","Local service","per service",None,2,False),
])
def test_full_category_business_workflow(instance,monkeypatch,category,item_name,unit,quantity,capacity,dates_enabled):
    app,c=instance;login_admin(c)
    d=publish(c,dest(c));monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    with client(app) as owner,client(app) as traveler,client(app) as guest:
        raw={"name":"Local owner","email":"category-owner@example.test","mobile":"9555555555","password":PW,"role":"business",
             "business":{"title":"Category test business","category":category,"destinationId":d["id"],"location":"Main road"}}
        response=owner.post(P+"/auth/register",json=raw)
        assert response.status_code==201,response.text
        assert response.json()["phone_verified"] is False
        reg(traveler,"traveler","category-traveler@example.test")
        r=owner.get(P+"/records").json()[0]
        assert r["data"]["category"]==category
        payload={"version":r["version"],"title":raw["business"]["title"],"category":category,"destinationId":d["id"],
                 "location":"Main road","description":"Local business details","public_contact":"9876543210",
                 "photo_ids":[],"photo_permission":False}
        listing_path=P+"/business-listings/"+r["id"]
        result=owner.put(listing_path,json=payload);assert result.status_code==200,result.text
        r=result.json();rid=r["id"];path=listing_path+"/catalogue";public=P+"/public/businesses/"+rid
        assert r["status"]=="review"
        assert guest.get(public).status_code==404
        offer={"id":"category-item","name":item_name,"price":"1200","unit":unit,"quantity":quantity,
               "capacity":capacity,"description":"Category details","available":True,"bookable":dates_enabled}
        assert traveler.put(path,json={"version":r["version"],"offers":[offer]}).status_code==403
        if not dates_enabled:
            bad={**offer,"bookable":True,"unit":"per day","quantity":2}
            assert owner.put(path,json={"version":r["version"],"offers":[bad]}).status_code==422
        result=owner.put(path,json={"version":r["version"],"offers":[offer]});assert result.status_code==200,result.text
        r=result.json();assert r["status"]=="review"
        assert owner.post(P+"/records/"+rid+"/decision",json={"version":r["version"],"action":"approve"}).status_code==403
        assert guest.get(public).status_code==404
        r=decision(c,r,"approve","Manually checked category")
        assert r["status"]=="approved" and r["published"]
        pub=guest.get(public).json()
        assert pub["data"]["category"]==category
        assert pub["data"]["public_contact"]=="+919876543210"
        assert pub["data"]["offers"][0]["name"]==item_name
        assert pub["data"]["offers"][0]["unit"]==unit
        assert pub["booking_enabled"] is False and pub["inquiry_enabled"] is True
        assert "email" not in pub["data"] and "owner_id" not in pub
        assert guest.post(P+"/inquiries",json={"record_id":rid,"message":"How much?"}).status_code==401
        assert owner.post(P+"/inquiries",json={"record_id":rid,"message":"Self enquiry"}).status_code==422
        inquiry=traveler.post(P+"/inquiries",json={"record_id":rid,"message":"Please share availability"})
        assert inquiry.status_code==201,inquiry.text
        iid=inquiry.json()["id"]
        assert owner.get(P+"/inquiries").json()[0]["incoming"] is True
        assert owner.put(P+"/inquiries/"+iid,json={"reply":"Please contact us for details","close":False}).status_code==200
        assert traveler.get(P+"/inquiries").json()[0]["reply"]=="Please contact us for details"
        result=owner.put(path,json={"version":r["version"],"offers":[{**offer,"price":"1400"}]})
        assert result.status_code==200,result.text
        updated=result.json();assert updated["published"] and updated["status"]=="review"
        assert guest.get(public).json()["data"]["offers"][0]["price"]=="1200"
        r=decision(c,updated,"approve")
        assert guest.get(public).json()["data"]["offers"][0]["price"]=="1400"
        verified=owner.post(P+"/auth/verify-phone",json={"firebase_token":"test-phone-555555555"})
        assert verified.status_code==200,verified.text
        assert guest.get(public).json()["booking_enabled"] is dates_enabled
        # New listings also expose a consistent empty catalogue before items are added.
        extra=owner.post(P+"/business-listings",json={k:v for k,v in payload.items() if k!="version"})
        assert extra.status_code==201,extra.text
        extra=decision(c,extra.json(),"approve")
        assert guest.get(P+"/public/businesses/"+extra["id"]).json()["data"]["offers"]==[]

def test_business_mobile_only_registration_login_and_recovery(instance,monkeypatch):
    from backend.api import BusinessLoginPhone,VerifiedPhone,Account
    from backend import mailer
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    sent=[]
    monkeypatch.setattr(mailer,"enabled",lambda:True)
    monkeypatch.setattr(mailer,"send_link",lambda *args:sent.append(args) or True)
    with client(app) as owner,client(app) as other,client(app) as guest:
        raw={"name":"Street vendor","mobile":"9111111111","password":PW,"role":"business",
             "business":{"title":"Local street food","category":"Street food","destinationId":d["id"],"location":"Market street"}}
        assert owner.post(P+"/auth/register",json={**raw,"mobile":""}).status_code==422
        response=owner.post(P+"/auth/register",json=raw);assert response.status_code==201,response.text
        u=response.json();assert u["email"]=="" and u["mobile"]=="+919111111111" and not u["phone_verified"]
        assert sent==[]
        assert owner.post(P+"/auth/request-email-verification").status_code==422
        with app.state.factory() as db:
            assert db.get(BusinessLoginPhone,u["id"]).phone==u["mobile"]
            assert db.get(VerifiedPhone,u["id"]) is None
            placeholder=db.get(Account,u["id"]).email
        assert other.post(P+"/auth/register",json={**raw,"mobile":"+91 91111 11111","email":"different@example.test"}).status_code==409
        assert other.post(P+"/auth/register",json={**raw,"mobile":"9222222222","email":placeholder}).status_code==422
        assert other.post(P+"/auth/login",json={"email":placeholder,"password":PW}).status_code==422
        assert other.post(P+"/auth/login",json={"mobile":"9111111111","password":"incorrect"}).status_code==401
        assert other.post(P+"/auth/admin/login",json={"mobile":"9111111111","password":PW}).status_code==422
        assert other.post(P+"/auth/login",json={"mobile":"+91 91111 11111","password":PW}).status_code==200
        assert other.get(P+"/auth/me").json()["id"]==u["id"]
        assert owner.get(P+"/auth/me").json()["email"]==""
        r=owner.get(P+"/records").json()[0]
        assert "mobile" not in r["data"] and not r["data"].get("public_contact")
        r=decision(owner,r,"submit");r=decision(c,r,"approve")
        assert "mobile" not in guest.get(P+"/public/businesses/"+r["id"]).json()["data"]
        assert c.get(P+"/admin/users",params={"q":"9111111111"}).json()[0]["mobile"]==u["mobile"]
        assert guest.post(P+"/auth/reset-mobile-password",json={"mobile":"9111111111","firebase_token":"test-phone-111111111","password":"New-password-12345"}).status_code==400
        assert owner.post(P+"/auth/verify-phone",json={"firebase_token":"test-phone-222222222"}).status_code==422
        assert owner.post(P+"/auth/verify-phone",json={"firebase_token":"test-phone-111111111"}).status_code==200
        response=guest.post(P+"/auth/reset-mobile-password",json={"mobile":"9111111111","firebase_token":"test-phone-111111111","password":"New-password-12345"})
        assert response.status_code==200,response.text
        assert owner.get(P+"/auth/me").status_code==401
        assert other.get(P+"/auth/me").status_code==401
        assert guest.post(P+"/auth/reset-mobile-password",json={"mobile":"9111111111","firebase_token":"test-phone-111111111","password":"Replay-password-12345"}).status_code==400
        assert owner.post(P+"/auth/login",json={"mobile":"9111111111","password":PW}).status_code==401
        assert owner.post(P+"/auth/login",json={"mobile":"9111111111","password":"New-password-12345"}).status_code==200
        assert owner.post(P+"/auth/change-password",json={"current_password":"bad","password":PW}).status_code==401
        assert owner.post(P+"/auth/change-password",json={"current_password":"New-password-12345","password":PW}).status_code==200
        assert owner.post(P+"/auth/delete-account",json={"password":PW,"confirmation":"DELETE"}).status_code==200
        with app.state.factory() as db:
            assert db.get(BusinessLoginPhone,u["id"]) is None and db.get(VerifiedPhone,u["id"]) is None

def test_legacy_business_login_link_and_verified_phone_migration(instance,monkeypatch):
    from backend.api import Account,BusinessLoginPhone,VerifiedPhone,migrate_business_login_phones
    app,c=instance;login_admin(c)
    d=publish(c,dest(c))
    monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","0")
    with client(app) as legacy,client(app) as verified,client(app) as other:
        with app.state.factory() as db:
            aid=uid();vid=uid()
            for account_id,email in [(aid,"legacy-owner@example.test"),(vid,"legacy-verified@example.test")]:
                db.add(Account(id=account_id,email=email,password=PH.hash(PW),name="Existing business",role="business",invite_code=secrets.token_hex(12),referred_by=None,created=now()))
            db.flush()
            db.add(VerifiedPhone(account_id=vid,phone="+919222222222",firebase_uid="test-phone-222222222",verified_at=now()))
            db.commit()
        migrate_business_login_phones(app.state.engine);migrate_business_login_phones(app.state.engine)
        assert verified.post(P+"/auth/login",json={"mobile":"9222222222","password":PW}).json()["id"]==vid
        assert legacy.post(P+"/auth/login",json={"email":"legacy-owner@example.test","password":PW}).json()["mobile"]==""
        link=P+"/auth/link-business-mobile"
        assert legacy.post(link,json={"mobile":"9333333333","password":"bad"}).status_code==401
        assert legacy.post(link,json={"mobile":"9222222222","password":PW}).status_code==409
        monkeypatch.setenv("BUSINESS_PHONE_OTP_REQUIRED","1")
        assert legacy.post(link,json={"mobile":"9333333333","password":PW}).status_code==422
        assert legacy.post(link,json={"mobile":"9333333333","password":PW,"firebase_token":"test-phone-444444444"}).status_code==422
        result=legacy.post(link,json={"mobile":"9333333333","password":PW,"firebase_token":"test-phone-333333333"})
        assert result.status_code==200,result.text
        assert result.json()["phone_verified"] is True and result.json()["email"]=="legacy-owner@example.test"
        assert other.post(P+"/auth/login",json={"mobile":"9333333333","password":PW}).json()["id"]==aid
        assert other.post(P+"/auth/login",json={"email":"legacy-owner@example.test","password":PW}).json()["id"]==aid
        assert legacy.post(link,json={"mobile":"9444444444","password":PW}).status_code==409
        raw={"name":"New owner","mobile":"9444444444","email":"optional@example.test","password":PW,"role":"business",
             "business":{"title":"Vendor","category":"Street food","destinationId":d["id"],"location":"Market"}}
        assert other.post(P+"/auth/register",json=raw).status_code==422
        assert other.post(P+"/auth/register",json={**raw,"firebase_token":"test-phone-555555555"}).status_code==422
        response=other.post(P+"/auth/register",json={**raw,"firebase_token":"test-phone-444444444"})
        assert response.status_code==201,response.text
        new_id=response.json()["id"]
        assert other.post(P+"/auth/login",json={"email":"optional@example.test","password":PW}).json()["id"]==new_id
        assert other.post(P+"/auth/login",json={"mobile":"9444444444","password":PW}).json()["id"]==new_id

def test_local_sponsorship_manual_receipts_capacity_rotation_eligibility(instance,monkeypatch):
    from backend.api import LocalSponsorship
    from backend import cashfree
    app,c=instance;login_admin(c)
    monkeypatch.setattr(cashfree,"credentials",lambda expected=None,**kwargs:None)
    d=publish(c,dest(c,"Choral test"));other_dest=publish(c,dest(c,"Mandu test"))
    with client(app) as b,client(app) as stranger,client(app) as guest:
        reg(b,"business","sponsor-owner@example.test",destination=d["id"],token="test-phone-111111111")
        reg(stranger,"business","sponsor-other@example.test",destination=d["id"],token="test-phone-222222222")
        r=b.get(P+"/records").json()[0];r=decision(b,r,"submit");r=decision(c,r,"approve")
        other=stranger.get(P+"/records").json()[0];other=decision(stranger,other,"submit");other=decision(c,other,"approve")
        pub=P+"/public-sponsorships/"+d["id"]
        assert guest.get(pub).json()==[]
        settings={"prices":{"15d":9900,"30d":17900,"180d":79900},"capacity":6,"overrides":{d["id"]:1},"support_phone":"9876543210"}
        assert b.put(P+"/admin/sponsorship-settings",json=settings).status_code==403
        assert c.put(P+"/admin/sponsorship-settings",json=settings).status_code==200
        mine=b.get(P+"/sponsorships").json()
        assert mine["support_phone"]=="+919876543210" and not mine["online"]
        assert mine["businesses"][0]["destination_id"]==d["id"]
        raw={"record_id":r["id"],"package":"15d","expected_amount":9900,"request_id":uid()}
        assert guest.post(P+"/sponsorships",json=raw).status_code==401
        assert stranger.post(P+"/sponsorships",json=raw).status_code==403
        assert b.post(P+"/sponsorships",json=raw).status_code==503
        manual={**raw,"method":"upi","reference":"UPI-TEST-001","received":True}
        assert b.post(P+"/admin/sponsorships",json=manual).status_code==403
        assert c.post(P+"/admin/sponsorships",json={**manual,"received":False}).status_code==422
        assert c.post(P+"/admin/sponsorships",json={**manual,"expected_amount":100}).status_code==409
        result=c.post(P+"/admin/sponsorships",json=manual);assert result.status_code==201,result.text
        campaign=result.json();cid=campaign["id"]
        assert campaign["status"]=="active" and campaign["ends"]-campaign["starts"]==15*86400
        assert c.post(P+"/admin/sponsorships",json=manual).json()["id"]==cid
        assert c.post(P+"/admin/sponsorships",json={**manual,"request_id":uid()}).status_code==409
        assert c.post(P+"/admin/sponsorships",json={**manual,"record_id":other["id"],"request_id":uid(),"reference":"UPI-TEST-002"}).status_code==409
        assert guest.get(P+"/public-sponsorships/"+other_dest["id"]).json()==[]
        shown=guest.get(pub).json();assert len(shown)==1 and shown[0]["business_id"]==r["id"]
        assert set(shown[0])=={"business_id","ticket"}
        assert "Sponsored" in guest.get("/destinations/"+d["id"]+"/").text
        assert "Sponsored" not in guest.get("/destinations/"+other_dest["id"]+"/").text
        ticket=shown[0]["ticket"]
        assert guest.post(P+"/sponsorship-events",json={"ticket":ticket+"x","event":"impression"}).status_code==422
        assert guest.post(P+"/sponsorship-events",json={"ticket":ticket,"event":"impression"}).status_code==202
        assert guest.post(P+"/sponsorship-events",json={"ticket":ticket,"event":"impression"}).status_code==429
        assert guest.post(P+"/sponsorship-events",json={"ticket":ticket,"event":"profile"}).status_code==202
        owned=b.get(P+"/sponsorships").json()["campaigns"][0]
        assert owned["impressions"]==1 and owned["profile_clicks"]==1 and "reference" not in owned
        assert stranger.get(P+"/sponsorships").json()["campaigns"]==[]
        assert c.get(P+"/admin/sponsorships").json()["gross_paid"]==9900
        assert c.get(P+"/admin/sponsorships").json()["destination_summary"][0]["held"]==1
        path=P+"/admin/sponsorships/"+cid
        assert b.put(path,json={"action":"suspend","note":"Test moderation"}).status_code==403
        assert c.put(path,json={"action":"suspend","note":"Test moderation"}).status_code==200
        assert guest.get(pub).json()==[]
        assert c.put(path,json={"action":"resume","note":"Checked business"}).status_code==200
        assert len(guest.get(pub).json())==1
        renewed=c.post(P+"/admin/sponsorships",json={**manual,"package":"30d","expected_amount":17900,"request_id":uid(),"reference":"CASH-TEST-003","method":"cash"})
        assert renewed.status_code==201,renewed.text
        renewal=renewed.json();assert renewal["status"]=="scheduled" and renewal["starts"]==campaign["ends"]
        assert len(guest.get(pub).json())==1
        with app.state.factory() as db:
            row=db.get(LocalSponsorship,cid);row.starts=now()-15*86400-5;row.ends=now()-5
            db.commit()
        assert guest.get(pub).json()==[]
        with app.state.factory() as db:
            row=db.get(LocalSponsorship,renewal["id"]);row.starts=now()-1;row.ends=now()+30*86400
            db.commit()
        assert len(guest.get(pub).json())==1
        r=decision(c,r,"archive","Test archive")
        assert guest.get(pub).json()==[]

def test_local_sponsorship_online_server_verified_activation(instance,monkeypatch):
    from backend import cashfree,gateway
    from backend.api import Order
    app,c=instance;login_admin(c)
    d=publish(c,dest(c,"Cashfree sponsorship destination"))
    with client(app) as b,client(app) as guest:
        response=b.post(P+"/auth/register",json={"name":"Cashfree vendor","mobile":"9333333333","password":PW,"role":"business","firebase_token":"test-phone-333333333","business":{"title":"Vendor","category":"Local shop","destinationId":d["id"],"location":"Market"}})
        assert response.status_code==201,response.text
        r=b.get(P+"/records").json()[0];r=decision(b,r,"submit");r=decision(c,r,"approve")
        for k,v in {"CASHFREE_MODE":"sandbox","CASHFREE_ENABLED":"1","CASHFREE_APP_ID":"test-client","CASHFREE_SECRET_KEY":"test-secret"}.items():monkeypatch.setenv(k,v)
        def forbidden(*args,**kwargs):raise AssertionError("New local sponsorship must never use Razorpay")
        monkeypatch.setattr(gateway,"ensure",forbidden)
        state={"created":False,"paid":False,"wrong":False,"refund":False,"duplicate":False,"cancelled":False,"captures":True}
        creations=[]
        def provider(row,path,method="GET",data=None,allow_missing=False,**kwargs):
            assert cashfree.handles(row) and row.offer_id=="cashfree:sandbox"
            if path=="links" and method=="POST":
                assert data["link_id"]==row.id and data["link_amount"]==799 and data["link_currency"]=="INR"
                assert data["customer_details"]["customer_phone"]=="9333333333"
                assert "customer_email" not in data["customer_details"]
                assert not data["link_partial_payments"] and not data["link_notify"]["send_sms"]
                assert data["link_meta"]["return_url"]==ORIGIN+"/live/?local_sponsorship="+r["id"]
                creations.append(data);state["created"]=True
            elif path=="links/"+row.id:
                if not state["created"]:assert allow_missing;return None
            elif path=="links/"+row.id+"/orders?status=PAID":
                return [{"order_id":"cf-test-order","link_id":row.id,"order_status":"PAID","order_amount":799,"order_currency":"INR"}] if state["paid"] else []
            elif path=="orders/cf-test-order/payments":
                if not state["paid"] or not state["captures"]:return []
                payments=[{"order_id":"cf-test-order","cf_payment_id":"12345678","payment_status":"SUCCESS","payment_amount":799,"payment_currency":"INR","is_captured":True}]
                if state["duplicate"]:payments.append({**payments[0],"cf_payment_id":"99999999"})
                return payments
            elif path=="orders/cf-test-order/refunds":
                return [{"order_id":"cf-test-order","cf_payment_id":"12345678","cf_refund_id":"111222","refund_status":"SUCCESS","refund_currency":"INR","refund_amount":799}] if state["refund"] else []
            elif path=="links/"+row.id+"/cancel" and method=="POST":
                state["cancelled"]=True;return {}
            else:raise AssertionError((path,method))
            return {"cf_link_id":"12345","link_id":row.id,"link_amount":1 if state["wrong"] else 799,"link_currency":"INR","link_status":"PAID" if state["paid"] else "CANCELLED" if state["cancelled"] else "ACTIVE","link_amount_paid":799 if state["paid"] else 0,"link_url":"https://payments-test.cashfree.com/links/local"}
        monkeypatch.setattr(cashfree,"call",provider)
        raw={"record_id":r["id"],"package":"180d","expected_amount":79900,"request_id":uid()}
        result=b.post(P+"/sponsorships",json=raw);assert result.status_code==201,result.text
        pending=result.json();oid=pending["id"];path=P+"/orders/"+oid+"/action";pub=P+"/public-sponsorships/"+d["id"]
        assert pending["status"]=="payment_pending" and pending["provider"]=="Cashfree" and not pending["starts"]
        assert b.post(P+"/sponsorships",json=raw).json()["id"]==oid
        assert b.post(P+"/sponsorships",json={**raw,"request_id":uid()}).status_code==409
        assert guest.get(pub).json()==[]
        state["wrong"]=True
        assert b.post(path,json={"action":"pay"}).status_code==409
        assert guest.get(pub).json()==[]
        state["wrong"]=False
        assert b.post(path,json={"action":"pay"}).json()["payment_url"]=="https://payments-test.cashfree.com/links/local"
        assert len(creations)==1
        assert b.post(path,json={"action":"pay"}).status_code==200
        assert len(creations)==1
        assert guest.get(pub).json()==[]
        state["paid"]=True;state["captures"]=False
        assert b.post(path,json={"action":"refresh"}).json()["status"]=="payment_review"
        assert guest.get(pub).json()==[]
        state["captures"]=True;state["duplicate"]=True
        assert b.post(path,json={"action":"refresh"}).json()["status"]=="payment_review"
        assert guest.get(pub).json()==[]
        state["duplicate"]=False
        assert b.post(path,json={"action":"refresh"}).json()["status"]=="paid"
        current=b.get(P+"/sponsorships").json()["campaigns"][0]
        assert current["status"]=="active" and current["ends"]-current["starts"]==180*86400
        assert len(guest.get(pub).json())==1
        assert b.post(path,json={"action":"refresh"}).json()["status"]=="paid"
        assert b.get(P+"/sponsorships").json()["campaigns"][0]["starts"]==current["starts"]
        assert b.post(path,json={"action":"cancel"}).json()["status"]=="refund_required"
        assert guest.get(pub).json()==[]
        state["refund"]=True
        assert b.post(path,json={"action":"refresh"}).json()["status"]=="refunded"
        with app.state.factory() as db:
            order=db.get(Order,oid);assert order.provider_id=="cf_12345" and order.payment_id=="cf_12345678"
        state.update(created=False,paid=False,refund=False,cancelled=False)
        raw["request_id"]=uid()
        pending=b.post(P+"/sponsorships",json=raw).json();path=P+"/orders/"+pending["id"]+"/action"
        assert b.post(path,json={"action":"pay"}).status_code==200
        assert b.post(path,json={"action":"cancel"}).json()["status"]=="cancelled"
        assert guest.get(pub).json()==[]
        state.update(created=False,cancelled=False)
        raw["request_id"]=uid()
        pending=b.post(P+"/sponsorships",json=raw).json();path=P+"/orders/"+pending["id"]+"/action"
        with app.state.factory() as db:
            order=db.get(Order,pending["id"]);order.offer_id="";db.commit()
        assert b.post(path,json={"action":"pay"}).status_code==409
        assert b.post(path,json={"action":"cancel"}).json()["status"]=="cancelled"

def test_admin_website_settings_logo_and_contact(instance):
    app,c=instance;login_admin(c)
    with client(app) as guest,client(app) as member:
        reg(member,"traveler","settings-visitor@example.test")
        path=P+"/admin/settings"
        payload={"data":{"contact_email":"support@example.test","contact_phone":"9876543210","contact_whatsapp":"+919876543211","operator_name":"Example operator","operator_address":"Indore"}}
        assert guest.put(path,json=payload).status_code==401
        assert member.put(path,json=payload).status_code==403
        assert c.put(path,json={"data":{"contact_phone":"123"}}).status_code==422
        assert c.put(path,json=payload).status_code==200
        d=guest.get(P+"/public-settings").json()
        assert d["contact_phone"]=="+919876543210" and d["contact_whatsapp"]=="+919876543211"
        assert "tel:+919876543210" in guest.get("/contact.html").text
        assert "https://wa.me/919876543211" in guest.get("/contact.html").text
        buf=io.BytesIO();Image.new("RGBA",(480,120),(10,70,40,100)).save(buf,format="PNG")
        headers={"Origin":ORIGIN,"Content-Type":"image/png"}
        assert member.post(P+"/admin/site-logo",content=buf.getvalue(),headers=headers).status_code==403
        assert c.post(P+"/admin/site-logo",content=b"not an image",headers=headers).status_code==422
        assert guest.get(P+"/site-logo").status_code==404
        response=c.post(P+"/admin/site-logo",content=buf.getvalue(),headers=headers)
        assert response.status_code==201,response.text
        result=guest.get(P+"/site-logo")
        assert result.status_code==200 and result.headers["content-type"]=="image/png"
        with Image.open(io.BytesIO(result.content)) as image:
            assert image.mode=="RGBA" and image.size==(480,120)
        assert guest.get(P+"/catalog").json()["settings"]["logo"]=="/api/v1/site-logo"
        for url in ["/destinations/","/guides/","/contact.html"]:
            assert 'src="/api/v1/site-logo"' in guest.get(url).text
        assert c.put(path,json={"data":{"logo":""}}).status_code==200
        assert guest.get(P+"/site-logo").status_code==404
        assert guest.get(P+"/public-settings").json()["contact_phone"]=="+919876543210"

def test_admin_cashfree_keys_are_write_only_encrypted_and_versioned(instance,monkeypatch):
    from backend import cashfree
    from backend.api import SiteSetting,Order
    from backend.payment_settings import CONFIG,KEY_PREFIX
    app,c=instance;login_admin(c)
    monkeypatch.setenv("APP_ENV","development")
    monkeypatch.setenv("CASHFREE_ENABLED","0")
    path=P+"/admin/cashfree-settings"
    raw={"mode":"sandbox","enabled":True,"live_approved":False,"app_id":"example-admin-app","secret_key":"example-admin-secret","password":PW}
    with client(app) as guest,client(app) as member:
        reg(member,"traveler","nonadmin@example.test")
        assert guest.get(path).status_code==401
        assert member.get(path).status_code==403
        assert member.put(path,json=raw).status_code==403
        assert c.put(path,json={**raw,"password":"incorrect"}).status_code==401
        assert c.put(path,json={**raw,"secret_key":""}).status_code==422
        assert c.put(path,json={**raw,"mode":"production"}).status_code==422
        r=c.put(path,json=raw);assert r.status_code==200,r.text
        assert r.json()["configured"] and r.json()["has_keys"]
        for url in [path,P+"/admin/operations",P+"/public-settings",P+"/catalog"]:
            body=c.get(url).text
            assert raw["secret_key"] not in body and raw["app_id"] not in body
        with app.state.factory() as db:
            cfg=db.get(SiteSetting,CONFIG).value;rev=cfg["revision"]
            stored=db.get(SiteSetting,KEY_PREFIX+rev).value
            assert "ciphertext" in stored and raw["secret_key"] not in str(stored)
            assert cashfree.credentials(db=db)==("sandbox",raw["app_id"],raw["secret_key"])
            assert cashfree.marker(db)=="cashfree:sandbox:"+rev
        d=publish(c,dest(c,"Configured Cashfree destination"))
        with client(app) as b:
            reg(b,"business","configured-cashfree@example.test",destination=d["id"],token="test-phone-111111111")
            record=b.get(P+"/records").json()[0];record=decision(b,record,"submit");record=decision(c,record,"approve")
            assert b.get(P+"/sponsorships").json()["online"] is True
            order=b.post(P+"/sponsorships",json={"record_id":record["id"],"package":"15d","expected_amount":9900,"request_id":uid()})
            assert order.status_code==201,order.text
            oid=order.json()["id"]
            with app.state.factory() as db:
                saved=db.get(Order,oid);assert cashfree.order_revision(saved)==rev
            r=c.put(path,json={**raw,"app_id":"rotated-admin-app","secret_key":"rotated-admin-secret"})
            assert r.status_code==200,r.text
            with app.state.factory() as db:
                assert cashfree.credentials(db=db)==("sandbox","rotated-admin-app","rotated-admin-secret")
                assert cashfree.credentials("sandbox",db=db,revision=rev,legacy=True)==("sandbox",raw["app_id"],raw["secret_key"])
            r=c.put(path,json={**raw,"enabled":False,"app_id":"","secret_key":""})
            assert r.status_code==200 and not r.json()["configured"] and r.json()["has_keys"]
            assert b.get(P+"/sponsorships").json()["online"] is False
            with app.state.factory() as db:
                assert cashfree.credentials(db=db) is None
                assert cashfree.credentials("sandbox",db=db,revision=rev,legacy=True)==("sandbox",raw["app_id"],raw["secret_key"])


def test_onboarding_fee_gate_and_verified_payment(instance,monkeypatch):
    from backend import cashfree
    from backend.api import Order
    from sqlalchemy import select
    app,a=instance
    login_admin(a);d=publish(a,dest(a))
    with client(app) as b:
        owner=reg(b,"business","onboarding@example.test",destination=d["id"])
        r=b.get(P+"/records").json()[0];rid=r["id"]
        assert r["onboarding_due"] and not r["onboarding_ready"]
        payload={"version":r["version"],"title":"New paid shop","category":"Local shop","destinationId":d["id"],"location":"Indore","description":"A local shop","public_contact":"9876543210","hours":"","website":"","photo_ids":[],"photo_permission":False}
        saved=b.put(P+"/business-listings/"+rid,json=payload)
        assert saved.status_code==200,saved.text
        r=saved.json();assert r["status"]=="draft" and r["onboarding_due"] and r["onboarding_ready"]
        assert b.post(P+"/records/"+rid+"/decision",json={"version":r["version"],"action":"submit"}).status_code==402
        assert a.post(P+"/records/"+rid+"/decision",json={"version":r["version"],"action":"approve"}).status_code==402
        assert b.get(P+"/public/businesses/"+rid).status_code==404
        route=P+"/business-onboarding/"+rid
        assert b.get(route).json()["amount"]==24900
        monkeypatch.setattr(cashfree,"credentials",lambda *a,**kw:("sandbox","key","secret"))
        monkeypatch.setattr(cashfree,"marker",lambda db:"cashfree:sandbox")
        first=b.post(route)
        assert first.status_code==200,first.text
        order=first.json()["order"];oid=order["id"]
        assert order["amount"]==24900 and order["kind"]=="onboarding"
        assert b.post(route).json()["order"]["id"]==oid
        link="https://payments-test.cashfree.com/links/test"
        def snapshot(db,row,origin,create=False):
            return {"id":"cf_12345","short_url":link,"reference_id":row.id,"amount":row.amount,"currency":"INR","status":"created","amount_paid":0,"payments":[]}
        monkeypatch.setattr(cashfree,"ensure",snapshot)
        action=P+"/orders/"+oid+"/action"
        assert b.post(action,json={"action":"pay"}).json()["status"]=="payment_pending"
        assert b.get(route).json()["due"]
        def paid(db,row,origin,create=False):
            return {**snapshot(db,row,origin),"status":"paid","amount_paid":24900,"payments":[{"payment_id":"cf_98765","status":"captured","amount":24900}]}
        monkeypatch.setattr(cashfree,"ensure",paid)
        result=b.post(action,json={"action":"refresh"})
        assert result.status_code==200,result.text
        assert result.json()["status"]=="paid"
        assert not b.get(route).json()["due"]
        r=b.get(P+"/records").json()[0];assert r["status"]=="review"
        r=decision(a,r,"approve");assert r["published"]
        assert b.get(P+"/public/businesses/"+rid).status_code==200
        payload.update(version=r["version"],description="Edited after payment")
        r=b.put(P+"/business-listings/"+rid,json=payload).json()
        assert r["status"]=="review" and not r["onboarding_due"]
        assert b.post(route).json()["due"] is False
        with app.state.factory() as db:
            assert len(list(db.scalars(select(Order).where(Order.record_id==rid))))==1

def test_onboarding_events_admin_and_dates(instance):
    from backend.festivals import DEFAULTS,visible
    app,a=instance
    assert len(visible(DEFAULTS,"2026-12-28"))==2
    assert [x["id"] for x in visible(DEFAULTS,"2026-12-29")]==["mandu-festival-2026"]
    assert not visible(DEFAULTS,"2027-01-02")
    assert a.get(P+"/admin/events").status_code==401
    login_admin(a)
    cfg=a.get(P+"/admin/events").json()
    assert cfg["enabled"] and len(cfg["events"])==2
    cfg["events"].append({"id":"future-test","title":"Future festival","location":"MP","start_date":"2099-01-01","end_date":"2099-01-02","description":"Test","source_url":"https://example.org","enabled":True})
    res=a.put(P+"/admin/events",json=cfg);assert res.status_code==200,res.text
    cfg=res.json()
    assert any(e["id"]=="future-test" for e in a.get(P+"/catalog").json()["events"])
    cfg["enabled"]=False
    res=a.put(P+"/admin/events",json=cfg);assert res.status_code==200,res.text
    assert a.get(P+"/catalog").json()["events"]==[]
    assert len(a.get(P+"/admin/events").json()["events"])==3
    assert a.put(P+"/admin/events",json=cfg).status_code==409


def test_admin_attractions_direct_publish_without_image_credit(instance):
    from backend.api import Record,Audit
    from sqlalchemy import select
    app,a=instance;login_admin(a)
    destination=publish(a,dest(a))
    did=destination["id"]
    data={"title":"Baijnath Mahadev","destinationId":did,"category":"Spiritual",
          "description":"A local temple","image":"https://example.org/temple.jpg"}
    created=a.post(P+"/records",json={"kind":"attractions","data":data})
    assert created.status_code==201,created.text
    r=created.json();rid=r["id"]
    assert r["published"] and r["status"]=="approved"
    assert a.get(P+"/public/attractions/"+rid).json()["data"]["image"]==data["image"]
    assert a.get(P+"/public/attractions?destination_id="+did).json()[0]["id"]==rid
    edited=a.put(P+"/records/"+rid,json={"version":r["version"],"data":{**data,"title":"Updated temple","license":"Rights not confirmed"}})
    assert edited.status_code==200,edited.text
    r=edited.json();assert r["status"]=="approved" and r["published"]
    assert a.get(P+"/public/attractions/"+rid).json()["data"]["title"]=="Updated temple"
    assert a.put(P+"/records/"+rid,json={"version":r["version"]-1,"data":data}).status_code==409
    assert a.put(P+"/records/"+rid,json={"version":r["version"],"data":{**data,"destinationId":"missing"}}).status_code==422
    assert a.get(P+"/public/attractions/"+rid).json()["data"]["title"]=="Updated temple"
    pending=dest(a,"Not yet published")
    assert a.post(P+"/records",json={"kind":"attractions","data":{**data,"destinationId":pending["id"]}}).status_code==422
    # Uploaded media is public immediately, with no invented attribution.
    buf=io.BytesIO();Image.new("RGB",(20,20),"green").save(buf,"PNG")
    m=a.post(P+"/media",content=buf.getvalue(),headers={"Content-Type":"image/png"})
    assert m.status_code==201,m.text
    media=m.json()
    r=a.put(P+"/records/"+rid,json={"version":r["version"],"data":{**data,"mediaId":media["id"],"image":"","credit":"","license":""}}).json()
    with client(app) as traveler:
        reg(traveler,"traveler","direct-attraction-traveler@example.test")
        assert traveler.get(media["url"]).status_code==200
        assert traveler.post(P+"/records",json={"kind":"attractions","data":data}).status_code==403
        assert traveler.put(P+"/records/"+rid,json={"version":r["version"],"data":data}).status_code==403
        assert traveler.post(P+"/records/"+rid+"/decision",json={"version":r["version"],"action":"publish"}).status_code==403
    assert a.get(P+"/public/attractions/"+rid).json()["data"]["image"]==media["url"]
    r=decision(a,r,"archive","Temporarily hidden")
    assert a.get(P+"/public/attractions/"+rid).status_code==404
    restored=a.put(P+"/records/"+rid,json={"version":r["version"],"data":data})
    assert restored.status_code==200 and restored.json()["published"]
    # Existing pending attractions can be published directly without review.
    with app.state.factory() as db:
        db.add(Record(id="legacy-pending-attraction",kind="attractions",owner_id=None,status="review",version=2,draft=data,published=None,updated=now(),review_note="Image credit and confirmed rights required"))
        db.commit()
    response=a.post(P+"/records/legacy-pending-attraction/decision",json={"version":2,"action":"publish"})
    assert response.status_code==200,response.text
    assert response.json()["published"] and response.json()["review_note"]==""
    assert a.get(P+"/public/attractions/legacy-pending-attraction").status_code==200
    with app.state.factory() as db:
        assert db.scalar(select(Audit.id).where(Audit.record_id==rid,Audit.action=="publish"))


@pytest.mark.parametrize("fmt,mime",[
    ("JPEG","image/jpeg"),("JPEG","image/jfif"),("JPEG","image/pjpeg"),
    ("JPEG","application/octet-stream"),("PNG","image/png"),
    ("WEBP","image/webp"),("AVIF","image/avif"),("AVIF","application/octet-stream"),
])
def test_raster_upload_formats(instance,fmt,mime):
    from backend.entries import image_bytes
    import base64
    app,a=instance;login_admin(a)
    buf=io.BytesIO()
    Image.new("RGB",(420,300),"#335544").save(buf,format=fmt)
    raw=buf.getvalue()
    media=a.post(P+"/media",content=raw,headers={"Content-Type":mime})
    assert media.status_code==201,media.text
    got=a.get(media.json()["url"])
    assert got.status_code==200 and got.headers["content-type"]=="image/jpeg"
    with Image.open(io.BytesIO(got.content)) as im:
        assert im.format=="JPEG" and im.size==(420,300)
    logo=a.post(P+"/admin/site-logo",content=raw,headers={"Content-Type":mime})
    assert logo.status_code==201,logo.text
    with Image.open(io.BytesIO(a.get(P+"/site-logo").content)) as im:
        assert im.format=="PNG" and im.size==(420,300)
    with Image.open(io.BytesIO(image_bytes(base64.b64encode(raw).decode()))) as im:
        assert im.format=="JPEG" and im.size==(420,300)

def test_raster_upload_rejects_invalid_payloads(instance):
    app,a=instance;login_admin(a)
    gif=io.BytesIO();Image.new("RGB",(10,10),"green").save(gif,format="GIF")
    for path in (P+"/media",P+"/admin/site-logo"):
        for mime,raw,expected in [
            ("image/avif",b"not a real AVIF",422),
            ("image/jfif",b"<svg/>",422),
            ("application/octet-stream",gif.getvalue(),422),
            ("image/svg+xml",b"<svg/>",415),
            ("image/webp",b"x"*(3*1024*1024+1),413)
        ]:
            result=a.post(path,content=raw,headers={"Content-Type":mime})
            assert result.status_code==expected,result.text


def test_admin_media_has_no_lifetime_quota(instance):
    from backend.api import Media,Record
    from sqlalchemy import select,func
    app,a=instance;login_admin(a)
    aid=a.get(P+"/auth/me").json()["id"]
    d=publish(a,dest(a))
    buf=io.BytesIO();Image.new("RGB",(32,32),"green").save(buf,"JPEG")
    raw=buf.getvalue()
    headers={"Content-Type":"image/jpeg"}
    with client(app) as creator:
        cid=reg(creator,"creator","media-quota-creator@example.test")["id"]
        with app.state.factory() as db:
            old_ids=[uid() for _ in range(100)]
            db.add_all([Media(id=mid,owner_id=aid,content=raw,created=now()) for mid in old_ids])
            db.add_all([Media(id=uid(),owner_id=cid,content=raw,created=now()) for _ in range(100)])
            db.commit()
        # Keep an existing published image live; quota changes must not delete it.
        r=draft(a,"attractions",{"title":"Existing attraction","destinationId":d["id"],"category":"Nature","mediaId":old_ids[0]})
        assert r["published"]
        for _ in range(21):
            response=a.post(P+"/media",content=raw,headers=headers)
            assert response.status_code==201,response.text
        mid=response.json()["id"]
        updated=a.put(P+"/records/"+r["id"],json={"version":r["version"],"data":{**r["data"],"mediaId":mid}})
        assert updated.status_code==200,updated.text
        assert a.get(P+"/public/attractions/"+r["id"]).json()["data"]["image"]==P+"/media/"+mid
        assert a.get(P+"/media/"+old_ids[0]).status_code==200
        denied=creator.post(P+"/media",content=raw,headers=headers)
        assert denied.status_code==409 and denied.json()["detail"]=="Media quota reached"
        with app.state.factory() as db:
            assert db.scalar(select(func.count()).select_from(Media).where(Media.owner_id==aid))==121
            assert db.scalar(select(func.count()).select_from(Media).where(Media.owner_id==cid))==100


def test_admin_destination_save_publishes_new_cover_and_preserves_existing_draft_workflow(instance):
    from backend.api import Record,Audit
    from sqlalchemy import select
    app,a=instance;login_admin(a)
    original=publish(a,dest(a,"Lakshmani test"))
    rid=original["id"]
    buf=io.BytesIO();Image.new("RGB",(320,240),"green").save(buf,"JPEG")
    uploaded=a.post(P+"/media",content=buf.getvalue(),headers={"Content-Type":"image/jpeg"})
    assert uploaded.status_code==201,uploaded.text
    media=uploaded.json()
    data={**original["data"],"mediaId":media["id"],"source":"","credit":"","license":""}
    draft_result=a.put(P+"/records/"+rid,json={"version":original["version"],"data":data})
    assert draft_result.status_code==200,draft_result.text
    pending=decision(a,draft_result.json(),"submit")
    assert pending["status"]=="review"
    with client(app) as guest:
        old=guest.get(P+"/public/destinations/"+rid).json()
        assert not old["data"].get("image")
        # No second upload: promote the already-saved draft and its media in one transaction.
        live=a.put(P+"/records/"+rid,json={"version":pending["version"],"data":pending["data"],"publish_now":True})
        assert live.status_code==200,live.text
        r=live.json();assert r["published"] and r["status"]=="approved"
        assert guest.get(P+"/public/destinations/"+rid).json()["data"]["image"]==media["url"]
        row=next(x for x in guest.get(P+"/catalog").json()["records"] if x["id"]==rid)
        assert row["data"]["image"]==media["url"]
        assert guest.get(media["url"]).status_code==200
        assert a.put(P+"/records/"+rid,json={"version":pending["version"],"data":data,"publish_now":True}).status_code==409
        invalid=a.put(P+"/records/"+rid,json={"version":r["version"],"data":{**data,"mediaId":"f"*32},"publish_now":True})
        assert invalid.status_code==422
        assert guest.get(P+"/public/destinations/"+rid).json()["data"]["image"]==media["url"]
    new=a.post(P+"/records",json={"kind":"destinations","data":{**data,"title":"Another direct destination"},"publish_now":True})
    assert new.status_code==201,new.text
    assert new.json()["published"] and new.json()["status"]=="approved"
    with client(app) as creator:
        reg(creator,"creator","destination-direct-creator@example.test")
        denied=creator.post(P+"/records",json={"kind":"creators","data":{"title":"Creator","category":"Travel"},"publish_now":True})
        assert denied.status_code==403
    with app.state.factory() as db:
        assert db.get(Record,rid).published_media_id==media["id"]
        assert db.scalar(select(Audit.id).where(Audit.record_id==rid,Audit.action=="publish",Audit.note=="Direct administrator destinations publication"))


def test_pageviews_ist_totals_retry_dedup_admin_and_bot_exclusion(instance,monkeypatch):
    from datetime import datetime,timezone
    from backend import api
    from backend.pageviews import day_at
    app,a=instance;login_admin(a)
    before=int(datetime(2026,12,28,18,29,59,tzinfo=timezone.utc).timestamp())
    after=before+1
    assert day_at(before)=="2026-12-28" and day_at(after)=="2026-12-29"
    # Patch clock after logging in; use a future-enough session expiry in the test.
    from backend.api import LoginSession
    from sqlalchemy import update
    with app.state.factory() as db:
        db.execute(update(LoginSession).values(expires=after+86400));db.commit()
    clock=[before]
    monkeypatch.setattr(api,"now",lambda:clock[0])
    # Seed an older measured day, then cross midnight in India during collection.
    from backend.api import Metric
    from backend.pageviews import summary
    with app.state.factory() as db:
        db.add(Metric(key="pageview:2026-12-27",count=12));db.commit()
        assert summary(db,before)["today"]==0 and summary(db,after)["total"]==12
    path=P+"/pageviews"
    headers={"User-Agent":"Mozilla/5.0 Chrome/140.0 Safari/537.36","Sec-Fetch-Site":"same-origin","Origin":ORIGIN}
    def data():return {"view_id":uid(),"surface":"explorer"}
    with client(app) as guest:
        first=data()
        res=guest.post(path,json=first,headers=headers)
        assert res.status_code==202 and res.json()["counted"],res.text
        assert guest.post(path,json=first,headers=headers).json()["counted"] is False
        assert guest.post(path,json=data(),headers={**headers,"User-Agent":"Googlebot"}).json()["counted"] is False
        assert guest.post(path,json=data(),headers={**headers,"Sec-GPC":"1"}).json()["counted"] is False
        assert guest.post(path,json=data(),headers={**headers,"Sec-Purpose":"prefetch"}).json()["counted"] is False
        assert guest.post(path,json=data(),headers={**headers,"Origin":"https://other.example"}).status_code==403
        assert guest.post(path,json={"view_id":"invalid","surface":"explorer"},headers=headers).status_code==422
        assert guest.post(path,json={**data(),"surface":"admin"},headers=headers).status_code==422
        assert guest.get(P+"/admin/metrics").status_code==401
        assert a.get(P+"/admin/metrics").json()["pageviews"]["today"]==1
        clock[0]=after
        assert a.get(P+"/admin/metrics").json()["pageviews"]["today"]==0
        assert guest.post(path,json=first,headers=headers).json()["counted"] is False
        assert guest.post(path,json=data(),headers=headers).json()["counted"] is True
    assert a.post(path,json=data(),headers=headers).json()["counted"] is False
    result=a.get(P+"/admin/metrics").json()
    assert result["pageviews"]["today"]==1 and result["pageviews"]["day"]=="2026-12-29"
    assert result["pageviews"]["total"]==14
    assert result["pageviews"]["since"]=="2026-12-27"
    assert not any(e["key"].startswith("pageview:") for e in result["events"])


def test_admin_overview_counts_only_published_destinations_and_attractions(instance):
    app,a=instance;login_admin(a)
    def counts():
        m=a.get(P+"/admin/metrics").json()
        return m["published_destinations"],m["published_attractions"]
    assert counts()==(0,0)
    d=dest(a,"Unpublished destination")
    assert counts()==(0,0)
    d=publish(a,d)
    assert counts()==(1,0)
    r=draft(a,"attractions",{"title":"Live attraction","category":"Nature","destinationId":d["id"]})
    assert r["published"] and counts()==(1,1)
    dest(a,"Another draft")
    assert counts()==(1,1)
    # A pending destination edit leaves the existing public revision live.
    edit=a.put(P+"/records/"+d["id"],json={"version":d["version"],"data":{**d["data"],"title":"Updated destination"}})
    assert edit.status_code==200,edit.text
    assert counts()==(1,1)
    decision(a,r,"archive","Hide attraction")
    assert counts()==(1,0)
    decision(a,edit.json(),"archive","Hide destination")
    assert counts()==(0,0)


def test_admin_record_image_status_uses_public_revision_not_draft(instance):
    app,a=instance;login_admin(a)
    d=publish(a,dest(a,"Image status destination"))
    rid=d["id"]
    def row(id):
        return next(x for x in a.get(P+"/records").json() if x["id"]==id)
    assert row(rid)["published_image"]==""
    buf=io.BytesIO();Image.new("RGB",(32,32),"green").save(buf,"JPEG")
    m=a.post(P+"/media",content=buf.getvalue(),headers={"Content-Type":"image/jpeg"})
    assert m.status_code==201,m.text
    media=m.json()
    draft_result=a.put(P+"/records/"+rid,json={"version":d["version"],"data":{**d["data"],"mediaId":media["id"]}})
    assert draft_result.status_code==200,draft_result.text
    pending=row(rid)
    assert pending["data"]["mediaId"]==media["id"] and pending["published_image"]==""
    live=a.put(P+"/records/"+rid,json={"version":pending["version"],"data":pending["data"],"publish_now":True})
    assert live.status_code==200,live.text
    assert row(rid)["published_image"]==media["url"]
    assert a.get(P+"/public/destinations/"+rid).json()["data"]["image"]==media["url"]
    attraction=draft(a,"attractions",{"title":"Image status attraction","category":"Nature","destinationId":rid,"image":"https://example.org/cover.webp"})
    assert row(attraction["id"])["published_image"]=="https://example.org/cover.webp"
    archived=decision(a,attraction,"archive","Hidden")
    assert not archived["published"] and row(attraction["id"])["published_image"]==""


def test_public_event_pages_seo_archive_and_admin_visibility(instance):
    import json,re
    app,a=instance
    listing=a.get("/guides/events/")
    assert listing.status_code==200 and "Madhya Pradesh" in listing.text
    mandu="/guides/events/mandu-festival-2026/"
    pachmarhi="/guides/events/pachmarhi-mahotsav-2026/"
    assert mandu in listing.text and pachmarhi in listing.text
    page=a.get(mandu)
    assert page.status_code==200 and a.head(mandu).status_code==200
    assert "Abhijeet Sawant" in page.text and "Surendra Sharma" in page.text
    assert 'rel="canonical" href="'+ORIGIN+mandu+'"' in page.text
    schema=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page.text,re.S).group(1))
    assert schema["@type"]=="Event" and schema["startDate"]=="2026-12-29" and schema["endDate"]=="2027-01-01"
    assert schema["isAccessibleForFree"] is True and schema["location"]["address"]["addressLocality"]=="Mandu"
    assert "Official event information" in page.text
    old=a.get(pachmarhi)
    assert old.status_code==200 and "Nikita Gandhi" in old.text and "Day-wise programme" in old.text
    assert mandu in a.get("/sitemap.xml").text and pachmarhi in a.get("/sitemap.xml").text
    assert a.get("/guides/events/not-an-event/").status_code==404
    login_admin(a)
    cfg=a.get(P+"/admin/events").json()
    cfg["enabled"]=False
    cfg["events"][0]["details"]="Edited event information <script>alert(1)</script>"
    cfg["events"][0]["image_url"]="https://example.org/mandu.jpg"
    res=a.put(P+"/admin/events",json=cfg);assert res.status_code==200,res.text
    cfg=res.json()
    assert not a.get(P+"/catalog").json()["events"]
    page=a.get(mandu)
    assert page.status_code==200 and "Edited event information" in page.text
    assert "<script>alert(1)</script>" not in page.text
    assert 'property="og:image" content="https://example.org/mandu.jpg"' in page.text
    cfg["events"][0]["enabled"]=False
    assert a.put(P+"/admin/events",json=cfg).status_code==200
    assert a.get(mandu).status_code==404 and mandu not in a.get("/sitemap.xml").text
    assert a.get(pachmarhi).status_code==200


def test_event_cover_upload_and_public_visibility(instance):
    import json,re
    app,a=instance;login_admin(a)
    with client(app) as guest:
        path="/guides/events/mandu-festival-2026/"
        assert "Destination photo (not the festival itself)" in guest.get(path).text
        cfg=a.get(P+"/admin/events").json()
        assert cfg["events"][0]["image_kind"]=="destination"
        buf=io.BytesIO();Image.new("RGB",(320,240),"green").save(buf,"JPEG")
        uploaded=a.post(P+"/media",content=buf.getvalue(),headers={"Content-Type":"image/jfif"})
        assert uploaded.status_code==201,uploaded.text
        url=uploaded.json()["url"]
        assert guest.get(url).status_code in (401,403,404)
        cfg["events"][0].update(image_url=url,image_kind="event",image_credit="",image_source="",image_license_url="")
        saved=a.put(P+"/admin/events",json=cfg)
        assert saved.status_code==200,saved.text
        cfg=saved.json()
        assert guest.get(url).status_code==200
        page=guest.get(path)
        assert 'src="'+url+'"' in page.text
        schema=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page.text,re.S).group(1))
        assert schema["image"]==[ORIGIN+url]
        assert url in guest.get("/guides/events/").text
        cfg["enabled"]=False
        saved=a.put(P+"/admin/events",json=cfg);assert saved.status_code==200,saved.text
        cfg=saved.json()
        assert guest.get(url).status_code==200
        cfg["events"][0]["enabled"]=False
        saved=a.put(P+"/admin/events",json=cfg);assert saved.status_code==200,saved.text
        cfg=saved.json()
        assert guest.get(url).status_code in (401,403,404)
        assert guest.get(path).status_code==404
        cfg["events"][0].update(enabled=True,image_url="/api/v1/media/"+"f"*32)
        assert a.put(P+"/admin/events",json=cfg).status_code==422
        cfg["events"][0].update(image_url="",image_kind="event")
        saved=a.put(P+"/admin/events",json=cfg);assert saved.status_code==200,saved.text
        assert a.get(P+"/admin/events").json()["events"][0]["image_url"]==""
        assert guest.get(url).status_code in (401,403,404)


def test_place_entry_without_coordinates_can_be_reviewed_and_published(instance):
    from urllib.parse import urlsplit,parse_qs
    from backend.entries import PlaceInput,place_data,map_url
    from fastapi import HTTPException
    app,a=instance;login_admin(a)
    payload=entry_payload("Unmapped local waterfall")
    payload["place"].pop("latitude");payload["place"].pop("longitude")
    payload["place"]["source"]=""
    d=place_data(PlaceInput(**payload["place"]))
    assert d["latitude"] is None and d["longitude"] is None
    assert urlsplit(map_url(d)).hostname=="www.google.com"
    assert "Unmapped local waterfall" in parse_qs(urlsplit(map_url(d)).query)["query"][0]
    with pytest.raises(HTTPException):place_data(PlaceInput(**{**d,"latitude":22.5}))
    with client(app) as guest:
        res=guest.post(P+"/entries",json=payload)
        assert res.status_code==201,res.text
        sid=res.json()["id"]
        review=a.get(P+"/admin/entries/"+sid).json()
        assert review["place"]["latitude"] is None and review["place"]["longitude"] is None
        cover=review["photos"][0]["id"]
        result=a.put(P+"/admin/entries/"+sid,json={"status":"published","note":"Reviewed actual location and photograph.","verified":True,"place":{**review["place"],"source":review["map_url"]},"photo_ids":[cover],"cover_id":cover})
        assert result.status_code==200,result.text
        rid=result.json()["destination_id"]
        public=guest.get(P+"/public/destinations/"+rid).json()["data"]
        assert public["latitude"] is None and public["longitude"] is None
        assert "exact coordinates not supplied" in public["coordinate_scope"]
        assert guest.get("/destinations/"+rid+"/").status_code==200
        assert guest.get("/guides/near-indore/").status_code==200
        assert rid not in guest.get("/guides/near-indore/").text
        assert guest.get(P+"/catalog").status_code==200
        row=next(r for r in a.get(P+"/records").json() if r["id"]==rid)
        saved=a.put(P+"/records/"+rid,json={"version":row["version"],"data":{**row["data"],"latitude":"","longitude":""},"publish_now":True})
        assert saved.status_code==200,saved.text


def test_entry_account_is_not_created_if_place_already_exists(instance):
    from backend import legal
    from sqlalchemy import select
    app,a=instance;login_admin(a)
    d=publish(a,dest(a,"Existing public waterfall"))
    payload=entry_payload("Existing public waterfall")
    payload["place"]["district"]="Indore"
    payload.update(contact_email="new-duplicate-entry@example.test",create_account=True,password=PW,policy_version=legal.VERSION)
    with client(app) as guest:
        res=guest.post(P+"/entries",json=payload)
        assert res.status_code==409,res.text
        assert guest.get(P+"/auth/me").status_code==401
    with app.state.factory() as db:
        assert db.scalar(select(Account).where(Account.email==payload["contact_email"])) is None

def test_media_credits_include_event_photos_without_inline_labels(instance):
    app,a=instance
    with client(app) as guest:
        page=guest.get("/guides/events/mandu-festival-2026/")
        assert page.status_code==200
        assert "Destination photo (not the festival itself)" in page.text
        assert '<figcaption>' not in page.text
        credits=guest.get("/guides/media-credits/")
        assert credits.status_code==200
        assert "Mandu Festival 2026" in credits.text
        assert "Pachmarhi Mahotsav 2026" in credits.text
        assert "https://creativecommons.org/licenses/by-sa/4.0/" in credits.text
