"""V10 API. Same-origin session cookies; database-backed draft/published revisions."""
import hashlib
import hmac
import io
import os
import re
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date
from urllib.parse import urlsplit
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (JSON, Boolean, ForeignKey, Integer, LargeBinary, String, Text,
                        create_engine, select, func, update, delete, event)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from sqlalchemy.exc import IntegrityError
from PIL import Image, ImageOps, UnidentifiedImageError
from .phone import web_config, verified_claims, verify_firebase
from .business import BUSINESS_TYPES, LEGACY_TYPES, offers

TYPES = ("destinations", "attractions", "gallery", "businesses", "creators", "reels", "ads", "knowledge")
ROLES = ("traveler", "creator", "business")
OWNER_TYPES = {"creator": {"creators", "reels"}, "business": {"businesses"}}
COOKIE = "mpghoomo_session"
PH = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY = PH.hash("not-a-real-password")
ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
INVITE = re.compile(r"^[a-z0-9]{16,32}$")
IMAGE_LIMIT = 3 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 12_000_000
def uid(): return uuid.uuid4().hex
def now(): return int(time.time())
def fail(status, detail): raise HTTPException(status_code=status, detail=detail)
def digest(v): return hashlib.sha256(v.encode()).hexdigest()
def clean(v, n):
    if not isinstance(v, str): fail(422, "Text field required")
    v = v.strip()
    if len(v) > n: fail(422, "Field too long")
    return v
def https(v):
    if not v: return ""
    try:
        u = urlsplit(v)
        if u.scheme != "https" or not u.hostname or u.username or u.password or any(c.isspace() for c in v): raise ValueError()
    except ValueError: fail(422, "Use a valid HTTPS URL")
    return v

class Base(DeclarativeBase): pass
class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(512))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    invite_code: Mapped[str] = mapped_column(String(32), unique=True)
    referred_by: Mapped[str | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    created: Mapped[int] = mapped_column(Integer)
class VerifiedPhone(Base):
    __tablename__ = "verified_phones"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True)
    phone: Mapped[str] = mapped_column(String(16), unique=True)
    verified_at: Mapped[int] = mapped_column(Integer)

class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), index=True)
    expires: Mapped[int] = mapped_column(Integer, index=True)
class RateBucket(Base):
    __tablename__ = "rate_buckets"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer)
    expires: Mapped[int] = mapped_column(Integer, index=True)
class Record(Base):
    __tablename__ = "content_records"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    version: Mapped[int] = mapped_column(Integer)
    draft: Mapped[dict] = mapped_column(JSON)
    published: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    published_media_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    published_destination_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    updated: Mapped[int] = mapped_column(Integer)
    review_note: Mapped[str] = mapped_column(Text)
class Audit(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"))
    record_id: Mapped[str] = mapped_column(String(80), index=True)
    action: Mapped[str] = mapped_column(String(32))
    version: Mapped[int] = mapped_column(Integer)
    at: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(Text)
class Journey(Base):
    __tablename__ = "journeys"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    destination_id: Mapped[str] = mapped_column(ForeignKey("content_records.id"), primary_key=True)
    saved: Mapped[bool] = mapped_column(Boolean)
    visited: Mapped[bool] = mapped_column(Boolean)
class Media(Base):
    __tablename__ = "media"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), index=True)
    content: Mapped[bytes] = mapped_column(LargeBinary(length=16777215))
    created: Mapped[int] = mapped_column(Integer)
class Metric(Base):
    __tablename__ = "metrics"
    key: Mapped[str] = mapped_column(String(140), primary_key=True)
    count: Mapped[int] = mapped_column(Integer)

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Register(Input):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    password: str = Field(min_length=12, max_length=128)
    role: str = "traveler"
    via: str = Field(default="", max_length=32)
    firebase_token: str = Field(default="", max_length=8192)
    business: dict | None = None
class PhoneProof(Input):
    firebase_token: str = Field(min_length=10, max_length=8192)
class Login(Input):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)
class Draft(Input):
    kind: str
    data: dict
class Edit(Input):
    version: int = Field(ge=1)
    data: dict
class Decision(Input):
    version: int = Field(ge=1)
    action: str
    note: str = Field(default="", max_length=500)
class JourneyInput(Input):
    saved: bool
    visited: bool
class EventInput(Input):
    event: str
    destination_id: str = Field(default="", max_length=80)

FIELDS = {
    "destinations": {"title", "hindi", "district", "category", "latitude", "longitude", "description", "headline", "tags", "featured", "hidden", "source", "image", "credit", "license", "mediaId"},
    "attractions": {"title", "destinationId", "category", "description", "source", "image", "credit", "license", "mediaId"},
    "gallery": {"title", "destinationId", "category", "image", "credit", "license", "location", "source", "description", "mediaId"},
    "businesses": {"title", "destinationId", "district", "location", "category", "description", "source", "image", "credit", "license", "mediaId", "offers"},
    "creators": {"title", "district", "category", "description", "source", "image", "credit", "license", "mediaId"},
    "reels": {"title", "destinationId", "creator", "category", "source", "description"},
    "ads": {"title", "advertiser", "destinationId", "category", "image", "credit", "license", "source", "start", "end", "description", "mediaId"},
    "knowledge": {"title", "destinationId", "category", "description", "source", "checked"},
}
REQUIRED = {
    "destinations": {"title", "hindi", "district", "category", "latitude", "longitude", "description"},
    "attractions": {"title", "destinationId", "category"},
    "gallery": {"title", "destinationId", "credit", "license", "location"},
    "businesses": {"title", "district", "location", "category"},
    "creators": {"title", "category"},
    "reels": {"title", "destinationId", "creator", "category", "source"},
    "ads": {"title", "advertiser", "category", "source"},
    "knowledge": {"title", "destinationId", "category", "description", "source"},
}
def validate_data(kind, data, db, actor=None, publish=False):
    if kind not in TYPES or not isinstance(data, dict) or set(data) - FIELDS[kind]: fail(422, "Unknown record type or fields")
    out = {}
    for k, v in data.items():
        if k == "offers": v = offers(v)
        elif k in ("latitude", "longitude"):
            try: v = float(v)
            except (ValueError, TypeError): fail(422, "Invalid coordinates")
            if not - (90 if k == "latitude" else 180) <= v <= (90 if k == "latitude" else 180): fail(422, "Invalid coordinates")
        elif k in ("featured", "hidden"):
            if not isinstance(v, bool): fail(422, "Boolean required")
        else:
            v = clean(v, 2000 if k == "description" else 800 if k in ("source", "image") else 300)
            if k in ("source", "image"): v = https(v)
        out[k] = v
    if any(k not in out or out[k] == "" for k in REQUIRED[kind]): fail(422, "Complete required fields")
    if kind == "businesses":
        if out.get("category") not in BUSINESS_TYPES + LEGACY_TYPES: fail(422,"Choose a supported business type")
        if actor and actor.role=="business" and (out.get("category") not in BUSINESS_TYPES or not out.get("destinationId")): fail(422,"Choose a specific business type and destination")
    dest = out.get("destinationId")
    if dest:
        r = db.scalar(select(Record).where(Record.id==dest).with_for_update()) if publish else db.get(Record, dest)
        if not r or r.kind != "destinations" or (publish and r.published is None): fail(422, "Linked destination not available")
    if kind == "reels":
        u = urlsplit(out["source"])
        if u.hostname not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "instagram.com", "www.instagram.com"}: fail(422, "Use an original YouTube or Instagram URL")
    if kind == "ads":
        try:
            start = date.fromisoformat(out["start"]) if out.get("start") else None
            end = date.fromisoformat(out["end"]) if out.get("end") else None
        except ValueError: fail(422, "Invalid campaign dates")
        if start and end and start > end: fail(422, "Invalid campaign dates")
    if out.get("mediaId"):
        m = db.get(Media, out["mediaId"])
        if not m or (actor and actor.role != "admin" and m.owner_id != actor.id): fail(422, "Media not available")
    if publish:
        if kind in {"destinations", "attractions", "gallery", "knowledge"} and not out.get("source"): fail(422, "Supporting source required")
        if kind == "gallery" and not (out.get("image") or out.get("mediaId")): fail(422, "Gallery image required")
        if out.get("image") or out.get("mediaId"):
            if not out.get("credit") or not out.get("license") or re.search(r"unknown|pending|not confirmed", out["license"], re.I): fail(422, "Image credit and confirmed rights required")
    return out

def create_app(database_url=None, origin=None, secure=None, secret=None, phone_verifier=None):
    if phone_verifier is not None and os.getenv("APP_ENV") == "production": raise RuntimeError("Custom phone verifier forbidden in production")
    phone_verifier = phone_verifier or verify_firebase
    database_url = database_url or os.getenv("DATABASE_URL", "sqlite:///./mpghoomo-dev.db")
    origin = (origin or os.getenv("APP_ORIGIN", "http://localhost:8000")).rstrip("/")
    secure = (os.getenv("COOKIE_SECURE", "1") == "1") if secure is None else secure
    secret = secret or os.getenv("APP_SECRET", "")
    if os.getenv("APP_ENV") == "production":
        if not database_url.startswith("mysql+pymysql://") or not origin.startswith("https://") or not secure or len(secret) < 32: raise RuntimeError("Production requires MySQL, HTTPS, secure cookies and APP_SECRET")
    secret = secret or secrets.token_hex(32)
    engine = create_engine(database_url, pool_pre_ping=True, **({"connect_args": {"check_same_thread": False}} if database_url.startswith("sqlite") else {}))
    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def sqlite_fk(conn, _): conn.execute("PRAGMA foreign_keys=ON")
    factory = sessionmaker(engine, expire_on_commit=False)
    @asynccontextmanager
    async def lifespan(app):
        # Explicit migration command for production; local dev/test bootstrap only.
        if os.getenv("APP_ENV") != "production": Base.metadata.create_all(engine)
        yield
        engine.dispose()
    app = FastAPI(title="MPGhoomo API", version="10.0", lifespan=lifespan, docs_url=None if os.getenv("APP_ENV") == "production" else "/docs", redoc_url=None)
    app.state.engine = engine
    app.state.factory = factory
    @app.middleware("http")
    async def security(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if request.headers.get("origin") not in {None, origin} or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Cross-origin mutation blocked"}, status_code=403)
            # Cookie-authenticated mutations must supply same-origin Origin (CLI can use explicit Origin).
            if request.cookies.get(COOKIE) and request.headers.get("origin") != origin:
                return JSONResponse({"detail": "Origin required"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response
    def db_dep():
        with factory() as db:
            try: yield db
            finally: db.rollback()
    def throttle(db, key, maximum, seconds=900):
        # Shared database limiter, hashed keys, fixed windows; never log raw IP.
        slot = now() // seconds
        key = hmac.new(secret.encode(), f"{key}:{slot}".encode(), hashlib.sha256).hexdigest()
        stmt = update(RateBucket).where(RateBucket.key == key, RateBucket.count < maximum).values(count=RateBucket.count+1)
        if db.execute(stmt).rowcount: db.commit(); return
        if db.get(RateBucket, key): db.rollback(); fail(429, "Too many requests; try later")
        try:
            db.add(RateBucket(key=key,count=1,expires=(slot+1)*seconds)); db.commit()
        except IntegrityError:
            db.rollback()
            if not db.execute(stmt).rowcount: db.rollback(); fail(429, "Too many requests; try later")
            db.commit()
    def actor(request: Request, db: Session = Depends(db_dep)):
        token = request.cookies.get(COOKIE, "")
        s = db.get(LoginSession, digest(token)) if 32 <= len(token) <= 128 else None
        if not s or s.expires <= now(): fail(401, "Sign in required")
        u = db.get(Account, s.account_id)
        if not u: fail(401, "Sign in required")
        return u
    def admin(u: Account = Depends(actor)):
        if u.role != "admin": fail(403, "Administrator required")
        return u
    def safe_user(u, db):
        return {"phone_verified":db.get(VerifiedPhone,u.id) is not None,"id":u.id,"name":u.name,"email":u.email,"role":u.role,"invite_code":u.invite_code,
                "referred_registrations":db.scalar(select(func.count()).select_from(Account).where(Account.referred_by == u.id))}
    def require_business_phone(db,u):
        if u.role=="business" and not db.get(VerifiedPhone,u.id): fail(403,"Verify your mobile before managing a business")
    def attach_phone(db,u,token):
        firebase_uid,phone=verified_claims(token,phone_verifier)
        if db.scalar(select(VerifiedPhone).where((VerifiedPhone.phone==phone)|(VerifiedPhone.firebase_uid==firebase_uid))): fail(409,"Mobile number already registered")
        db.add(VerifiedPhone(account_id=u.id,firebase_uid=firebase_uid,phone=phone,verified_at=now()))
    def start_session(db, u, response, request):
        old = request.cookies.get(COOKIE, "")
        if old: db.execute(delete(LoginSession).where(LoginSession.token_hash == digest(old)))
        token = secrets.token_urlsafe(48)
        db.add(LoginSession(token_hash=digest(token),account_id=u.id,expires=now()+86400*7))
        db.commit()
        response.set_cookie(COOKIE,token,max_age=86400*7,httponly=True,secure=secure,samesite="strict",path="/")
    def ip(request): return request.client.host if request.client else "unknown"
    def email_value(v):
        e = clean(v,254).lower()
        if not EMAIL.fullmatch(e): fail(422,"Invalid email")
        return e
    def locked(db,id):
        r = db.scalar(select(Record).where(Record.id==id).with_for_update())
        if not r: fail(404,"Record not found")
        return r
    def owner(r,u):
        if u.role != "admin" and r.owner_id != u.id: fail(403,"Not your record")
    def private(r):
        return {"id":r.id,"kind":r.kind,"status":r.status,"version":r.version,"data":r.draft,"published":r.published is not None,"review_note":r.review_note,"updated":r.updated}
    def public(r):
        data = dict(r.published)
        if r.published_media_id: data["image"] = "/api/v1/media/"+r.published_media_id
        return {"id":r.id,"kind":r.kind,"data":data}
    def audit(db,u,r,action,note=""):
        db.add(Audit(id=uid(),actor_id=u.id,record_id=r.id,action=action,version=r.version,at=now(),note=note))
    P="/api/v1"
    @app.get(P+"/health")
    def health(db: Session=Depends(db_dep)):
        db.execute(select(1))
        return {"status":"ok","version":"10.0"}
    @app.get(P+"/auth/phone-config")
    def phone_config():
        cfg=web_config()
        if not cfg: fail(503,"Firebase mobile verification is not configured")
        return cfg
    @app.post(P+"/auth/register",status_code=201)
    def register(x:Register,request:Request,response:Response,db:Session=Depends(db_dep)):
        throttle(db,"register:"+ip(request),12,3600)
        email=email_value(x.email)
        if x.role not in ROLES or not x.name.strip(): fail(422,"Invalid registration")
        business=None
        if x.role=="business":
            if not x.firebase_token: fail(422,"Mobile OTP verification required")
            if not x.business or set(x.business)!={"title","category","destinationId","location"}: fail(422,"Complete business type and destination")
            if x.business["category"] not in BUSINESS_TYPES: fail(422,"Choose a specific business type")
            dest_id=x.business["destinationId"]
            if not isinstance(dest_id,str) or not dest_id: fail(422,"Select a destination")
            dest=db.get(Record,dest_id)
            if not dest or dest.kind!="destinations" or not dest.published: fail(422,"Select a published destination")
            business=validate_data("businesses",{**x.business,"district":dest.published["district"],"offers":[]},db,publish=True)
        elif x.business is not None or x.firebase_token: fail(422,"Business fields only allowed for business registration")
        ref=db.scalar(select(Account).where(Account.invite_code==x.via)) if INVITE.fullmatch(x.via) else None
        u=Account(id=uid(),email=email,password=PH.hash(x.password),name=x.name.strip(),role=x.role,invite_code=secrets.token_hex(12),referred_by=ref.id if ref else None,created=now())
        db.add(u)
        try:
            db.flush()
            if business is not None:
                attach_phone(db,u,x.firebase_token)
                r=Record(id=uid(),kind="businesses",owner_id=u.id,status="draft",version=1,draft=business,published=None,updated=now(),review_note="")
                db.add(r); audit(db,u,r,"create")
            start_session(db,u,response,request)
        except IntegrityError: db.rollback(); fail(409,"Unable to register with these details")
        return safe_user(u,db)
    @app.post(P+"/auth/verify-phone")
    def verify_phone(x:PhoneProof,request:Request,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        if u.role!="business": fail(403,"Business account required")
        if db.get(VerifiedPhone,u.id): fail(409,"Mobile already verified")
        throttle(db,"phone:"+u.id,8)
        try:
            attach_phone(db,u,x.firebase_token); db.commit()
        except IntegrityError: db.rollback(); fail(409,"Mobile number already registered")
        return safe_user(u,db)
    @app.post(P+"/auth/login")
    def login(x:Login,request:Request,response:Response,db:Session=Depends(db_dep)):
        email=email_value(x.email)
        throttle(db,"login-ip:"+ip(request),60)
        throttle(db,"login-account:"+email,12)
        u=db.scalar(select(Account).where(Account.email==email))
        try: valid=PH.verify(u.password if u else DUMMY,x.password)
        except VerificationError: valid=False
        if not u or not valid: fail(401,"Invalid email or password")
        if PH.check_needs_rehash(u.password): u.password=PH.hash(x.password)
        start_session(db,u,response,request)
        return safe_user(u,db)
    @app.get(P+"/auth/me")
    def me(u:Account=Depends(actor),db:Session=Depends(db_dep)): return safe_user(u,db)
    @app.post(P+"/auth/logout")
    def logout(request:Request,response:Response,db:Session=Depends(db_dep)):
        t=request.cookies.get(COOKIE,"")
        if t: db.execute(delete(LoginSession).where(LoginSession.token_hash==digest(t))); db.commit()
        response.delete_cookie(COOKIE,path="/",secure=secure,httponly=True,samesite="strict")
        return {"ok":True}
    @app.get(P+"/public/{kind}")
    def browse(kind:str,limit:int=100,offset:int=0,destination_id:str="",db:Session=Depends(db_dep)):
        if kind not in TYPES or kind=="ads": fail(404,"Unknown public catalog")
        q=select(Record).where(Record.kind==kind,Record.published.is_not(None))
        if destination_id: q=q.where(Record.published_destination_id==destination_id)
        rows=db.scalars(q.order_by(Record.id).offset(max(0,offset)).limit(min(max(1,limit),100))).all()
        return [public(r) for r in rows]
    @app.get(P+"/public/{kind}/{id}")
    def detail(kind:str,id:str,db:Session=Depends(db_dep)):
        r=db.get(Record,id)
        if kind=="ads" or not r or r.kind!=kind or r.published is None: fail(404,"Not published")
        return public(r)
    @app.get(P+"/records")
    def records(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        q=select(Record).order_by(Record.updated.desc()).limit(500)
        if u.role!="admin": q=q.where(Record.owner_id==u.id)
        return [private(r) for r in db.scalars(q)]
    @app.post(P+"/records",status_code=201)
    def create(x:Draft,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u)
        if u.role!="admin" and x.kind not in OWNER_TYPES.get(u.role,set()): fail(403,"Role cannot create this record")
        throttle(db,"create:"+u.id,60,3600)
        data=validate_data(x.kind,x.data,db,u)
        r=Record(id=uid(),kind=x.kind,owner_id=u.id,status="draft",version=1,draft=data,published=None,updated=now(),review_note="")
        db.add(r); audit(db,u,r,"create"); db.commit()
        return private(r)
    @app.put(P+"/records/{id}")
    def edit(id:str,x:Edit,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u)
        r=locked(db,id); owner(r,u)
        if r.version!=x.version: fail(409,"Record changed; reload")
        if r.status=="archived": fail(409,"Reopen archived record first")
        data=dict(x.data)
        if r.kind=="businesses" and "offers" not in data and "offers" in r.draft: data["offers"]=r.draft["offers"]
        r.draft=validate_data(r.kind,data,db,u); r.status="draft"; r.version+=1; r.updated=now(); r.review_note=""
        audit(db,u,r,"edit"); db.commit(); return private(r)
    @app.post(P+"/records/{id}/decision")
    def decide(id:str,x:Decision,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u)
        r=locked(db,id); owner(r,u)
        if r.version!=x.version: fail(409,"Record changed; reload")
        a=x.action
        if a in {"approve","publish"} and r.kind=="businesses" and r.owner_id:
            creator=db.get(Account,r.owner_id)
            if creator and creator.role=="business" and not db.get(VerifiedPhone,creator.id): fail(403,"Business owner mobile verification required")
        if a!="submit" and u.role!="admin": fail(403,"Administrator decision required")
        allowed={"submit":{"draft","rejected"},"approve":{"review"},"reject":{"review"},"publish":{"approved"},"archive":{"draft","review","approved","rejected"},"reopen":{"archived","rejected"}}
        if a not in allowed or r.status not in allowed[a]: fail(409,"Invalid review transition")
        if a in {"reject","archive"} and not x.note.strip(): fail(422,"Reason required")
        if a in {"submit","approve","publish"}: validate_data(r.kind,r.draft,db,u,a in {"approve","publish"})
        if a=="archive" and r.kind=="destinations" and db.scalar(select(func.count()).select_from(Record).where(Record.published_destination_id==r.id)): fail(409,"Archive published dependent records first")
        if a=="publish":
            r.published=dict(r.draft); r.published_media_id=r.draft.get("mediaId") or None; r.published_destination_id=r.draft.get("destinationId") or None
        if a=="archive": r.published=None; r.published_media_id=None; r.published_destination_id=None
        r.status={"submit":"review","approve":"approved","reject":"rejected","publish":"approved","archive":"archived","reopen":"draft"}[a]
        r.review_note=x.note.strip(); r.version+=1; r.updated=now(); audit(db,u,r,a,r.review_note); db.commit(); return private(r)
    @app.get(P+"/admin/audit")
    def audits(u:Account=Depends(admin),db:Session=Depends(db_dep)):
        return [{"id":r.id,"actor_id":r.actor_id,"record_id":r.record_id,"action":r.action,"version":r.version,"at":r.at,"note":r.note} for r in db.scalars(select(Audit).order_by(Audit.at.desc()).limit(200))]
    @app.get(P+"/journey")
    def journey(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        return [{"destination_id":r.destination_id,"saved":r.saved,"visited":r.visited} for r in db.scalars(select(Journey).where(Journey.account_id==u.id))]
    @app.put(P+"/journey/{id}")
    def journey_save(id:str,x:JourneyInput,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        d=db.get(Record,id)
        if not d or d.kind!="destinations" or d.published is None: fail(404,"Destination not published")
        r=db.get(Journey,(u.id,id))
        if not r: r=Journey(account_id=u.id,destination_id=id,saved=x.saved,visited=x.visited); db.add(r)
        else: r.saved=x.saved; r.visited=x.visited
        db.commit(); return {"destination_id":id,**x.model_dump()}
    @app.post(P+"/media",status_code=201)
    async def upload(request:Request,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u)
        if u.role not in {"creator","business","admin"}: fail(403,"Contributor role required")
        throttle(db,"media:"+u.id,20,3600)
        if db.scalar(select(func.count()).select_from(Media).where(Media.owner_id==u.id))>=100: fail(409,"Media quota reached")
        if request.headers.get("content-type","").split(";")[0] not in {"image/jpeg","image/png","image/webp"}: fail(415,"Use JPEG, PNG or WebP")
        data=bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data)>IMAGE_LIMIT: fail(413,"Image exceeds 3 MB")
        try:
            with Image.open(io.BytesIO(data)) as im:
                if im.format not in {"JPEG","PNG","WEBP"} or im.width*im.height>12_000_000: fail(422,"Invalid image")
                im=ImageOps.exif_transpose(im).convert("RGB"); im.thumbnail((1600,1600))
                buf=io.BytesIO(); im.save(buf,format="JPEG",quality=83,optimize=True)
        except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError): fail(422,"Invalid image")
        m=Media(id=uid(),owner_id=u.id,content=buf.getvalue(),created=now())
        db.add(m); db.commit(); return {"id":m.id,"url":P+"/media/"+m.id}
    @app.get(P+"/media/{id}")
    def media(id:str,request:Request,db:Session=Depends(db_dep)):
        m=db.get(Media,id)
        if not m: fail(404,"Image unavailable")
        visible=db.scalar(select(func.count()).select_from(Record).where(Record.published_media_id==id))
        if not visible:
            u=actor(request,db)
            if u.role!="admin" and m.owner_id!=u.id: fail(404,"Image unavailable")
        return Response(m.content,media_type="image/jpeg")
    @app.post(P+"/events",status_code=202)
    def events(x:EventInput,request:Request,db:Session=Depends(db_dep)):
        if x.event not in {"catalog_view","destination_view","share_click"}: fail(422,"Unknown event")
        if x.destination_id:
            r=db.get(Record,x.destination_id)
            if not r or r.kind!="destinations" or r.published is None: fail(422,"Unknown destination")
        throttle(db,"events:"+ip(request),120,3600)
        key=str(now()//86400)+":"+x.event+":"+x.destination_id
        stmt=update(Metric).where(Metric.key==key).values(count=Metric.count+1)
        if not db.execute(stmt).rowcount:
            try: db.add(Metric(key=key,count=1)); db.flush()
            except IntegrityError: db.rollback(); db.execute(stmt)
        db.commit(); return {"accepted":True}
    @app.get(P+"/admin/metrics")
    def metrics(u:Account=Depends(admin),db:Session=Depends(db_dep)):
        return {"accounts":db.scalar(select(func.count()).select_from(Account).where(Account.role!="admin")),
                "referred_registrations":db.scalar(select(func.count()).select_from(Account).where(Account.referred_by.is_not(None))),
                "published_records":db.scalar(select(func.count()).select_from(Record).where(Record.published.is_not(None))),
                "events":[{"key":m.key,"count":m.count} for m in db.scalars(select(Metric).order_by(Metric.key.desc()).limit(200))]}
    return app

app = create_app()
