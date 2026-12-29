"""First-hand place submissions. Private pending data; explicit editorial publication."""
import base64
import binascii
import io
import json
import math
import re
import secrets
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from fastapi import Depends, Request, Response, HTTPException
from pydantic import Field, ValidationError
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from PIL import Image, ImageOps, UnidentifiedImageError
from .api import Input, Account, AccountState, Suggestion, SuggestionDetails, Record, Media, Audit, PolicyAcceptance, PH, EMAIL, COOKIE, GUEST_ENTRY_ID, GUEST_ENTRY_EMAIL, GUEST_ENTRY_ROLE, uid, now, fail, clean, https, notify, validate_data, record_media_ids
from . import legal, mailer
from .image_upload import FORMATS as UPLOAD_IMAGE_FORMATS, FORMAT_LABEL

DISTRICTS=frozenset(json.loads(Path(__file__).with_name("district_catalog.json").read_text(encoding="utf-8"))["districts"])
CATEGORIES=("Heritage","Nature","Hidden gems","Spiritual","Other")
MAX_BODY=3_800_000
MAX_PHOTO=550_000
PHOTO_LICENSE="Contributor permission for MPGhoomo display and resizing"
PHOTO_NOTE="Contributor photograph; resized and re-encoded for MPGhoomo. Display cropping may occur."
POLICY="2026-12-21-entry-v1"

class PlaceInput(Input):
    title: str=Field(min_length=2,max_length=160)
    hindi: str=Field(default="",max_length=160)
    city: str=Field(min_length=2,max_length=100)
    district: str=Field(max_length=100)
    category: str=Field(max_length=40)
    location: str=Field(min_length=3,max_length=300)
    latitude: float | None=None
    longitude: float | None=None
    description: str=Field(min_length=30,max_length=1500)
    visit_tip: str=Field(default="",max_length=800)
    source: str=Field(default="",max_length=800)
class EntryInput(Input):
    place: PlaceInput
    visited_on: str=Field(max_length=10)
    contact_name: str=Field(min_length=2,max_length=100)
    contact_email: str=Field(max_length=254)
    contact_phone: str=Field(max_length=20)
    public_credit: str=Field(default="",max_length=100)
    firsthand: bool
    rights: bool
    privacy: bool
    photos: list[str]=Field(min_length=1,max_length=5)
    create_account: bool=False
    password: str=Field(default="",max_length=128)
    policy_version: str=Field(default="",max_length=20)
class DecisionInput(Input):
    status: str
    note: str=Field(min_length=3,max_length=500)
    place: PlaceInput | None=None
    photo_ids: list[str]=Field(default_factory=list,max_length=5)
    cover_id: str=Field(default="",max_length=32)
    verified: bool=False

def place_data(x):
    d=x.model_dump()
    for k,v in list(d.items()):
        if isinstance(v,str): d[k]=v.strip()
    if any(len(d[k])<n for k,n in (("title",2),("city",2),("location",3),("description",30))):
        fail(422,"Complete place name, town/village, location and a useful description")
    if d["district"] not in DISTRICTS or d["category"] not in CATEGORIES:
        fail(422,"Select a Madhya Pradesh district and category")
    lat,lon=d["latitude"],d["longitude"]
    if (lat is None)!=(lon is None):
        fail(422,"Enter both coordinates or leave both empty")
    if lat is not None:
        if not math.isfinite(lat) or not math.isfinite(lon) or not (21<=lat<=27 and 74<=lon<=83):
            fail(422,"Check the Madhya Pradesh coordinates, or leave both empty")
        # Bounding rectangle is a coarse sanity check, not a district boundary test.
        d["latitude"]=round(lat,6);d["longitude"]=round(lon,6)
    d["source"]=https(d["source"])
    return d
def map_url(d):
    lat,lon=d.get("latitude"),d.get("longitude")
    query=f"{lat},{lon}" if lat is not None and lon is not None else ", ".join(dict.fromkeys(v for v in (d.get("title") or d.get("location"),d.get("city"),d.get("district"),"Madhya Pradesh","India") if v))
    return "https://www.google.com/maps/search/?"+urlencode({"api":1,"query":query})
def normalized(s):
    s=unicodedata.normalize("NFKC",s).casefold()
    return " ".join("".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in s).split())
def duplicate(db,d):
    # Names alone are not a geographical identity check; editor also reviews map/nearby results.
    for r in db.scalars(select(Record).where(Record.kind=="destinations",Record.published.is_not(None))):
        if r.published.get("district")==d["district"] and normalized(r.published.get("title",""))==normalized(d["title"]): return r.id
    return None
def image_bytes(encoded):
    if len(encoded)>((MAX_PHOTO+2)//3)*4:
        fail(413,"Each compressed photo must be below 550 KB")
    try:
        raw=base64.b64decode(encoded,validate=True)
        if not raw or len(raw)>MAX_PHOTO: fail(413,"Photo too large")
        with Image.open(io.BytesIO(raw),formats=UPLOAD_IMAGE_FORMATS) as im:
            if im.format not in UPLOAD_IMAGE_FORMATS or im.width*im.height>12_000_000 or min(im.size)<200:
                fail(422,"Use a clear "+FORMAT_LABEL+" photograph of at least 200px per side")
            im=ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1440,1440))
            out=io.BytesIO();im.save(out,"JPEG",quality=83,optimize=True)
            return out.getvalue()
    except (ValueError,binascii.Error,UnidentifiedImageError,OSError,Image.DecompressionBombError):
        fail(422,"Invalid photo")
def remove_unpublished(db,author,ids):
    ids=set(ids)
    if not ids:return
    used=set()
    for r in db.scalars(select(Record)):
        for data in (r.draft,r.published or {}):
            used.update(record_media_ids(data)&ids)
    for mid in ids-used:
        m=db.get(Media,mid)
        if m and m.owner_id==author: db.delete(m)

async def bounded_json(request):
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>MAX_BODY: fail(413,"Submission too large. Compress or reduce photos")
    try: return EntryInput.model_validate_json(data)
    except ValidationError: fail(422,"Check the required entry fields and photo count")

def guest_owner(db):
    # Existing foreign keys need an owner; this non-login identity is not a traveler.
    u=db.get(Account,GUEST_ENTRY_ID)
    if not u:
        try:
            with db.begin_nested():
                u=Account(id=GUEST_ENTRY_ID,email=GUEST_ENTRY_EMAIL,password=PH.hash(secrets.token_urlsafe(48)),
                          name="Internal guest submissions",role=GUEST_ENTRY_ROLE,invite_code=secrets.token_hex(12),referred_by=None,created=now())
                db.add(u);db.flush()
        except IntegrityError:
            u=db.scalar(select(Account).where(Account.id==GUEST_ENTRY_ID).with_for_update())
    if not u or u.role!=GUEST_ENTRY_ROLE: fail(503,"Guest submission storage unavailable")
    return u

def install(app,P,db_dep,actor,admin,throttle,ip,admin_event,start_session,safe_user,token_mail):
    @app.post(P+"/entries",status_code=201)
    async def submit(request:Request,response:Response,db=Depends(db_dep)):
        throttle(db,"entry-ip:"+ip(request),15,86400)
        u=None
        if request.cookies.get(COOKIE):
            try: u=actor(request,db)
            except HTTPException as exc:
                if exc.status_code!=401: raise
        if u: throttle(db,"entry-account:"+u.id,8,86400)
        x=await bounded_json(request)
        d=place_data(x.place)
        if not (x.firsthand and x.rights and x.privacy): fail(422,"Confirm first-hand visit, photo rights and privacy notice")
        try:
            visited=date.fromisoformat(x.visited_on)
            if visited>date.today() or visited.year<1900: raise ValueError()
        except ValueError: fail(422,"Enter a valid past or current visit date")
        contact_name=clean(x.contact_name,100)
        email=x.contact_email.strip().lower()
        phone=re.sub(r"[\s-]","",x.contact_phone)
        if re.fullmatch(r"[6-9]\d{9}",phone): phone="+91"+phone
        if len(contact_name)<2 or not EMAIL.fullmatch(email) or not re.fullmatch(r"\+91[6-9]\d{9}",phone):
            fail(422,"Enter your name, email and Indian mobile number")
        public_credit=clean(x.public_credit,100) or "MPGhoomo community contributor"
        if "@" in public_credit or re.search(r"\d{7,}",public_credit): fail(422,"Use a display name, not contact details, for public photo credit")
        if x.create_account:
            if u: fail(422,"You are already signed in")
            if len(x.password)<12 or x.policy_version!=legal.VERSION or email.endswith(".invalid"):
                fail(422,"Use at least 12 password characters and accept the current account terms")
        elif x.password or x.policy_version:
            fail(422,"Account details require opting in to account creation")
        if not u:
            throttle(db,"entry-email:"+email,8,86400)
            if x.create_account: throttle(db,"register:"+ip(request),12,3600)
        photos=[image_bytes(b) for b in x.photos]
        if len(set(photos))!=len(photos): fail(422,"Choose different photographs")
        created_account=False
        if u:
            db.scalar(select(Account).where(Account.id==u.id).with_for_update())
            state=db.get(AccountState,u.id)
            if state and state.suspended: fail(403,"Account suspended")
        elif x.create_account:
            # Registration is an optional convenience, not a prerequisite for
            # submitting a place. Never authenticate or attach to an existing
            # account just because the contributor entered its email address.
            if not db.scalar(select(Account.id).where(Account.email==email)):
                candidate=Account(id=uid(),email=email,password=PH.hash(x.password),name=contact_name,role="traveler",
                                  invite_code=secrets.token_hex(12),referred_by=None,created=now())
                try:
                    # No uncommitted submission data exists yet; throttle
                    # writes are already committed. Keep account, acceptance,
                    # photos and entry in the same transaction on SQLite/MySQL.
                    db.add(candidate);db.flush()
                    db.add(PolicyAcceptance(account_id=candidate.id,version=legal.VERSION,accepted_at=now()))
                    db.flush()
                    u=candidate;created_account=True
                except IntegrityError:
                    db.rollback()
                    # A simultaneous registration may have claimed the email.
                    # Never update the old account or authenticate as its owner.
                    if not db.scalar(select(Account.id).where(Account.email==email).with_for_update()):
                        raise
            # Existing account or a registration race: continue as a guest.
        if u is None:
            u=guest_owner(db)
            db.scalar(select(Account).where(Account.id==u.id).with_for_update())
        if duplicate(db,d): fail(409,"A destination with this name already exists in the district. Search the catalog first")
        # Apply the same pending-entry guard in both guest and account modes.
        # A fallback must not create a duplicate, nor can later sign-in bypass it.
        matching_email=SuggestionDetails.details["contact_email"].as_string()==email
        identity=matching_email if u.role==GUEST_ENTRY_ROLE else or_(Suggestion.author_id==u.id,matching_email)
        pending_q=select(Suggestion).outerjoin(SuggestionDetails,SuggestionDetails.suggestion_id==Suggestion.id).where(
            Suggestion.status=="review",identity)
        pending=list(db.scalars(pending_q.limit(5)))
        if any(r.district==d["district"] and normalized(r.title)==normalized(d["title"]) for r in pending):
            fail(409,"You already have this place awaiting review")
        if len(pending)>=5: fail(429,"Wait for existing entries to be reviewed before submitting more")
        sid=uid()
        r=Suggestion(id=sid,author_id=u.id,title=d["title"],district=d["district"],location=d["location"],
                     description=d["description"],source=d["source"],status="review",note="",created=now())
        db.add(r);db.flush()
        ids=[]
        for content in photos:
            mid=uid();db.add(Media(id=mid,owner_id=u.id,content=content,created=now()));ids.append(mid)
        db.add(SuggestionDetails(suggestion_id=sid,details={"place":d,"visited_on":visited.isoformat(),"contact_name":contact_name,
            "contact_email":email,"contact_phone":phone,"public_credit":public_credit,"photo_ids":ids,"consent_version":POLICY,
            "consented_at":now()},published_id=None,decided_at=None))
        if created_account:
            start_session(db,u,response,request)
            if mailer.enabled(): token_mail(db,u,"verify")
            return {"id":sid,"status":"review","account_created":True,"user":safe_user(u,db)}
        db.commit()
        return {"id":sid,"status":"review","account_created":False}
    @app.get(P+"/admin/entries/{id}")
    def detail(id:str,u:Account=Depends(admin),db=Depends(db_dep)):
        r=db.get(Suggestion,id);s=db.get(SuggestionDetails,id)
        if not r or not s: fail(404,"Entry not found")
        d=s.details
        return {"id":r.id,"status":r.status,"note":r.note,"created":r.created,"published_id":s.published_id,"guest":r.author_id==GUEST_ENTRY_ID,
                **d,"map_url":map_url(d["place"]),"photos":[{"id":m,"url":P+"/media/"+m} for m in d["photo_ids"]]}
    @app.put(P+"/admin/entries/{id}")
    def decision(id:str,x:DecisionInput,u:Account=Depends(admin),db=Depends(db_dep)):
        r=db.scalar(select(Suggestion).where(Suggestion.id==id).with_for_update())
        s=db.get(SuggestionDetails,id)
        if not r or not s: fail(404,"Entry not found")
        if r.status!="review": fail(409,"Entry already decided")
        note=clean(x.note,500)
        if len(note)<3 or x.status not in {"published","rejected"}: fail(422,"Enter a decision and review note")
        if x.status=="rejected":
            # Keep status/history for contributor; remove rejected private photo bytes.
            remove_unpublished(db,r.author_id,s.details["photo_ids"])
            s.details={**s.details,"photo_ids":[]}
            r.status="rejected";r.note=note;s.decided_at=now()
            admin_event(db,u,id,"entry-rejected",note)
            if r.author_id!=GUEST_ENTRY_ID: notify(db,r.author_id,"Place entry reviewed","Your place was not approved. Read the review note.","/live/#suggest")
            db.commit();return {"id":id,"status":"rejected"}
        if not x.verified or x.place is None: fail(422,"Verify location, sources, photos and public details before publishing")
        d=place_data(x.place)
        if not d["source"]: fail(422,"Add a supporting HTTPS source or reviewed map reference")
        # Keep explicit private contact identifiers out of the public fields.
        public_text=" ".join(str(v) for v in d.values()).casefold()
        contact_email=s.details["contact_email"].casefold()
        phone_digits=s.details["contact_phone"][-10:]
        if contact_email in public_text or phone_digits in re.sub(r"[^0-9]","",public_text):
            fail(422,"Remove the contributor email or mobile number from public place fields")
        if duplicate(db,d): fail(409,"A destination with the same name already exists in this district")
        ids=x.photo_ids
        if not ids or len(ids)!=len(set(ids)) or x.cover_id not in ids or not set(ids).issubset(s.details["photo_ids"]):
            fail(422,"Select submitted photos and one selected cover")
        for mid in ids:
            m=db.get(Media,mid)
            if not m or m.owner_id!=r.author_id: fail(422,"Submitted photograph unavailable")
        rid="entry-"+id
        if db.get(Record,rid): fail(409,"Destination already published")
        credit=s.details["public_credit"]
        common={"credit":credit,"license":PHOTO_LICENSE,"photo_note":PHOTO_NOTE}
        dest=validate_data("destinations",{"title":d["title"],"hindi":d["hindi"] or d["title"],"district":d["district"],"city":d["city"],"location":d["location"],
            "category":d["category"],"latitude":d["latitude"],"longitude":d["longitude"],"description":d["description"],"headline":d["title"],
            "tags":", ".join([d["district"],d["city"],d["category"]])[:300],"featured":False,"hidden":d["category"]=="Hidden gems",
            "source":d["source"],"coordinate_source":map_url(d),"coordinate_scope":"Contributor coordinates; editorially reviewed, not a road route." if d["latitude"] is not None else "Place-name map search; exact coordinates not supplied.",
            "visit_tip":d["visit_tip"] or "Confirm public access and current conditions before travel.","mediaId":x.cover_id,"photo_title":d["title"],**common},db,u,True)
        def published_record(record_id,kind,data,media,parent=None):
            db.add(Record(id=record_id,kind=kind,owner_id=None,status="approved",version=4,draft=dict(data),published=dict(data),
                          published_media_id=media,published_destination_id=parent,updated=now(),review_note="Community entry reviewed and approved"))
            db.flush()
            for action,v in (("submit",2),("approve",3),("publish",4)):
                db.add(Audit(id=uid(),actor_id=u.id,record_id=record_id,action=action,version=v,at=now(),note="Community entry publication"))
        published_record(rid,"destinations",dest,x.cover_id)
        for i,mid in enumerate(ids,1):
            g=validate_data("gallery",{"title":d["title"]+" – photo "+str(i),"destinationId":rid,"category":"photo","location":d["city"]+", "+d["district"],
                "description":PHOTO_NOTE,"source":d["source"],"mediaId":mid,**common},db,u,True)
            published_record(rid+"-photo-"+str(i),"gallery",g,mid,rid)
        # Unselected photos are not public and are no longer needed after review.
        remove_unpublished(db,r.author_id,set(s.details["photo_ids"])-set(ids))
        s.details={**s.details,"photo_ids":ids,"approved_place":d}
        s.published_id=rid;s.decided_at=now();r.status="published";r.note=note
        admin_event(db,u,id,"entry-published",note)
        if r.author_id!=GUEST_ENTRY_ID: notify(db,r.author_id,"Your discovery is live","Your place entry has been reviewed and published.","/#place/"+rid)
        db.commit()
        return {"id":id,"status":"published","destination_id":rid}
