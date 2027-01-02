"""V10 API. Same-origin session cookies; database-backed draft/published revisions."""
import hashlib
import base64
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
from fastapi.responses import JSONResponse, HTMLResponse
from . import mailer, seo, geo, legal, onboarding, festivals, pageviews, event_pages
from .mfa import verify_code
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (JSON, Boolean, ForeignKey, Integer, LargeBinary, String, Text,
                        create_engine, select, func, update, delete, event, or_)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from sqlalchemy.exc import IntegrityError
from PIL import Image, ImageOps, UnidentifiedImageError
from .image_upload import FORMATS as UPLOAD_IMAGE_FORMATS, FORMAT_LABEL, accepts_content_type
from .phone import web_config, verified_claims, verify_firebase, business_phone_required
from .business import BUSINESS_TYPES, LEGACY_TYPES, DATE_BOOKING_TYPES, offers

TYPES = ("destinations", "attractions", "gallery", "businesses", "creators", "reels", "ads", "knowledge")
ROLES = ("traveler", "creator", "business")
GUEST_ENTRY_ROLE = "system"
GUEST_ENTRY_EMAIL = "guest-entries@mpghoomo.invalid"
GUEST_ENTRY_ID = "00000000000000000000000000000001"
OWNER_TYPES = {"creator": {"creators", "reels"}, "business": {"businesses"}}
COOKIE = "mpghoomo_session"
PH = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY = PH.hash("not-a-real-password")
ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
INVITE = re.compile(r"^[a-z0-9]{16,32}$")
IMAGE_LIMIT = 3 * 1024 * 1024
BUSINESS_PHOTO_LIMIT = 6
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
class PolicyAcceptance(Base):
    __tablename__="policy_acceptances"
    account_id: Mapped[str]=mapped_column(ForeignKey("accounts.id"),primary_key=True)
    version: Mapped[str]=mapped_column(String(20))
    accepted_at: Mapped[int]=mapped_column(Integer)
class SupportTicket(Base):
    __tablename__="support_tickets"
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    email: Mapped[str]=mapped_column(String(254))
    topic: Mapped[str]=mapped_column(String(80))
    message: Mapped[str]=mapped_column(Text)
    status: Mapped[str]=mapped_column(String(16),index=True)
    created: Mapped[int]=mapped_column(Integer)
    closed: Mapped[int]=mapped_column(Integer,default=0)
class Notice(Base):
    __tablename__="notifications"
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    account_id: Mapped[str]=mapped_column(ForeignKey("accounts.id"),index=True)
    title: Mapped[str]=mapped_column(String(120))
    body: Mapped[str]=mapped_column(Text)
    path: Mapped[str]=mapped_column(String(200))
    read: Mapped[bool]=mapped_column(Boolean,default=False)
    created: Mapped[int]=mapped_column(Integer)
class Order(Base):
    __tablename__="commerce_orders"
    id: Mapped[str]=mapped_column(String(32),primary_key=True)
    kind: Mapped[str]=mapped_column(String(12),index=True)
    buyer_id: Mapped[str]=mapped_column(ForeignKey("accounts.id"),index=True)
    seller_id: Mapped[str|None]=mapped_column(ForeignKey("accounts.id"),nullable=True,index=True)
    record_id: Mapped[str]=mapped_column(ForeignKey("content_records.id"),index=True)
    offer_id: Mapped[str]=mapped_column(String(80))
    title: Mapped[str]=mapped_column(String(500))
    start: Mapped[str]=mapped_column(String(10))
    end: Mapped[str]=mapped_column(String(10))
    quantity: Mapped[int]=mapped_column(Integer)
    guests: Mapped[int]=mapped_column(Integer)
    amount: Mapped[int]=mapped_column(Integer)
    method: Mapped[str]=mapped_column(String(12))
    status: Mapped[str]=mapped_column(String(24),index=True)
    request_id: Mapped[str]=mapped_column(String(80))
    attempted: Mapped[bool]=mapped_column(Boolean,default=False)
    provider_id: Mapped[str]=mapped_column(String(80))
    payment_id: Mapped[str]=mapped_column(String(80))
    payment_url: Mapped[str]=mapped_column(String(500))
    expires: Mapped[int]=mapped_column(Integer)
    created: Mapped[int]=mapped_column(Integer)
    updated: Mapped[int]=mapped_column(Integer)
class LocalSponsorship(Base):
    __tablename__="local_sponsorships"
    order_id: Mapped[str]=mapped_column(ForeignKey("commerce_orders.id"),primary_key=True)
    record_id: Mapped[str]=mapped_column(ForeignKey("content_records.id"),index=True)
    destination_id: Mapped[str]=mapped_column(ForeignKey("content_records.id"),index=True)
    request_id: Mapped[str]=mapped_column(String(80))
    days: Mapped[int]=mapped_column(Integer)
    starts: Mapped[int]=mapped_column(Integer)
    ends: Mapped[int]=mapped_column(Integer,index=True)
    suspended: Mapped[bool]=mapped_column(Boolean,default=False)
    released: Mapped[bool]=mapped_column(Boolean,default=False)
    manual_reference: Mapped[str|None]=mapped_column(String(70),unique=True,nullable=True)
    note: Mapped[str]=mapped_column(Text)
    impressions: Mapped[int]=mapped_column(Integer,default=0)
    profile_clicks: Mapped[int]=mapped_column(Integer,default=0)
    call_clicks: Mapped[int]=mapped_column(Integer,default=0)
    whatsapp_clicks: Mapped[int]=mapped_column(Integer,default=0)
class OrderDay(Base):
    __tablename__="commerce_days"
    order_id: Mapped[str]=mapped_column(ForeignKey("commerce_orders.id"),primary_key=True)
    day: Mapped[str]=mapped_column(String(10),primary_key=True,index=True)
    record_id: Mapped[str]=mapped_column(String(80),index=True)
    offer_id: Mapped[str]=mapped_column(String(80))
    quantity: Mapped[int]=mapped_column(Integer)
class InventoryOverride(Base):
    __tablename__="inventory_overrides"
    record_id: Mapped[str]=mapped_column(ForeignKey("content_records.id"),primary_key=True)
    offer_id: Mapped[str]=mapped_column(String(80),primary_key=True)
    day: Mapped[str]=mapped_column(String(10),primary_key=True)
    quantity: Mapped[int]=mapped_column(Integer)
class DeletedAccount(Base):
    __tablename__="deleted_accounts"
    account_id: Mapped[str]=mapped_column(ForeignKey("accounts.id"),primary_key=True)
    created: Mapped[int]=mapped_column(Integer)
def notify(db,aid,title,body,path):
    if aid: db.add(Notice(id=uid(),account_id=aid,title=title[:120],body=body[:1000],path=path,read=False,created=now()))
class AdminMFA(Base):
    __tablename__ = "admin_mfa"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"),primary_key=True)
    encrypted_secret: Mapped[str] = mapped_column(String(512))
    last_counter: Mapped[int] = mapped_column(Integer,default=-1)
class AccountState(Base):
    __tablename__ = "account_states"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str] = mapped_column(Text, default="")
class MailToken(Base):
    __tablename__ = "mail_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(16))
    expires: Mapped[int] = mapped_column(Integer,index=True)
class SiteSetting(Base):
    __tablename__ = "site_settings"
    key: Mapped[str] = mapped_column(String(40),primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
class AdminEvent(Base):
    __tablename__ = "admin_events"
    id: Mapped[str] = mapped_column(String(32),primary_key=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"))
    target: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(Text)
    at: Mapped[int] = mapped_column(Integer)
class CreatorFollow(Base):
    __tablename__ = "creator_follows"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"),primary_key=True)
    creator_id: Mapped[str] = mapped_column(ForeignKey("content_records.id"),primary_key=True)
class Suggestion(Base):
    __tablename__ = "destination_suggestions"
    id: Mapped[str] = mapped_column(String(32),primary_key=True)
    author_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"),index=True)
    title: Mapped[str] = mapped_column(String(160))
    district: Mapped[str] = mapped_column(String(100))
    location: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(800))
    status: Mapped[str] = mapped_column(String(16))
    note: Mapped[str] = mapped_column(Text)
    created: Mapped[int] = mapped_column(Integer)
class SuggestionDetails(Base):
    __tablename__ = "destination_suggestion_details"
    suggestion_id: Mapped[str] = mapped_column(ForeignKey("destination_suggestions.id",ondelete="CASCADE"),primary_key=True)
    details: Mapped[dict] = mapped_column(JSON)
    published_id: Mapped[str | None] = mapped_column(String(80),nullable=True)
    decided_at: Mapped[int | None] = mapped_column(Integer,nullable=True)
class Inquiry(Base):
    __tablename__ = "inquiries"
    id: Mapped[str] = mapped_column(String(32),primary_key=True)
    sender_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"),index=True)
    recipient_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"),index=True)
    record_id: Mapped[str] = mapped_column(ForeignKey("content_records.id"))
    message: Mapped[str] = mapped_column(Text)
    reply: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    created: Mapped[int] = mapped_column(Integer)
class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(String(32),primary_key=True)
    author_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"),index=True)
    destination_id: Mapped[str] = mapped_column(ForeignKey("content_records.id"),index=True)
    rating: Mapped[int] = mapped_column(Integer)
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    created: Mapped[int] = mapped_column(Integer)
class VerifiedPhone(Base):
    __tablename__ = "verified_phones"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True)
    phone: Mapped[str] = mapped_column(String(16), unique=True)
    verified_at: Mapped[int] = mapped_column(Integer)

class BusinessLoginPhone(Base):
    """Private login identifier, independent of proof of mobile ownership."""
    __tablename__ = "business_login_phones"
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    phone: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)

class UsedPhoneReset(Base):
    __tablename__ = "used_phone_resets"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(Integer,index=True)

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
class BulkDestinations(Input):
    rows: list[dict] = Field(min_length=1,max_length=100)
class DeleteAccountInput(Input):
    password: str=Field(min_length=1,max_length=128)
    confirmation: str=Field(max_length=20)
class AccountDecision(Input):
    suspended: bool
    note: str = Field(min_length=1,max_length=500)
class SettingInput(Input):
    data: dict
class EmailRequest(Input):
    email: str = Field(max_length=254)
class EmailToken(Input):
    token: str = Field(min_length=32,max_length=128)
class ResetPassword(EmailToken):
    password: str = Field(min_length=12,max_length=128)
class FollowInput(Input):
    following: bool
class SuggestionInput(Input):
    title: str = Field(min_length=1,max_length=160)
    district: str = Field(min_length=1,max_length=100)
    location: str = Field(min_length=1,max_length=300)
    description: str = Field(min_length=3,max_length=1500)
    source: str = Field(default="",max_length=800)
class SuggestionDecision(Input):
    status: str
    note: str = Field(min_length=1,max_length=500)
class InquiryInput(Input):
    record_id: str = Field(max_length=80)
    message: str = Field(min_length=3,max_length=1500)
class ReplyInput(Input):
    reply: str = Field(max_length=1500)
    close: bool = False
class ReviewInput(Input):
    destination_id: str = Field(max_length=80)
    rating: int = Field(ge=1,le=5)
    body: str = Field(min_length=3,max_length=1200)
class ReviewDecision(Input):
    approved: bool
    note: str = Field(default="",max_length=500)
class SupportInput(Input):
    email: str=Field(max_length=254)
    topic: str=Field(max_length=80)
    message: str=Field(min_length=10,max_length=2000)
    consent: bool
class SupportDecision(Input):
    closed: bool
class Register(Input):
    policy_version: str=Field(default="",max_length=20)
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(default="",max_length=254)
    mobile: str = Field(default="",max_length=30)
    password: str = Field(min_length=12, max_length=128)
    role: str = "traveler"
    via: str = Field(default="", max_length=32)
    firebase_token: str = Field(default="", max_length=8192)
    business: dict | None = None
class PhoneProof(Input):
    firebase_token: str = Field(min_length=10, max_length=8192)
class LinkBusinessPhone(Input):
    mobile: str = Field(max_length=30)
    password: str = Field(min_length=1,max_length=128)
    firebase_token: str = Field(default="",max_length=8192)
class MobileReset(Input):
    mobile: str = Field(max_length=30)
    firebase_token: str = Field(min_length=10,max_length=8192)
    password: str = Field(min_length=12,max_length=128)
class ChangePassword(Input):
    current_password: str = Field(min_length=1,max_length=128)
    password: str = Field(min_length=12,max_length=128)
class Login(Input):
    email: str = Field(default="",max_length=254)
    mobile: str = Field(default="",max_length=30)
    password: str = Field(min_length=1, max_length=128)
    otp: str = Field(default="",max_length=6)
class Draft(Input):
    kind: str
    data: dict
    publish_now: bool = False
class Edit(Input):
    version: int = Field(ge=1)
    data: dict
    publish_now: bool = False
class BusinessListing(Input):
    version: int | None = Field(default=None,ge=1)
    title: str = Field(min_length=1,max_length=160)
    destinationId: str = Field(min_length=1,max_length=80)
    category: str = Field(min_length=1,max_length=100)
    location: str = Field(min_length=1,max_length=300)
    description: str = Field(default="",max_length=2000)
    public_contact: str = Field(default="",max_length=30)
    hours: str = Field(default="",max_length=300)
    website: str = Field(default="",max_length=800)
    photo_ids: list[str] = Field(default_factory=list,max_length=BUSINESS_PHOTO_LIMIT)
    photo_permission: bool = False
class BusinessCatalogue(Input):
    version: int = Field(ge=1)
    offers: list[dict] = Field(max_length=50)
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
    "businesses": {"title", "destinationId", "district", "location", "category", "description", "source", "image", "credit", "license", "mediaId", "mediaIds", "offers", "hours", "public_contact", "website"},
    "creators": {"title", "district", "category", "description", "source", "image", "credit", "license", "mediaId", "languages", "portfolio", "public_contact"},
    "reels": {"title", "destinationId", "creator", "category", "source", "description"},
    "ads": {"title", "advertiser", "destinationId", "category", "image", "credit", "license", "source", "start", "end", "description", "mediaId"},
    "knowledge": {"title", "destinationId", "category", "description", "source", "checked"},
}
for _fields in FIELDS.values(): _fields.update({"title_hi","description_hi"})
FIELDS["destinations"].update({"headline_hi","coordinate_source","coordinate_scope","visit_tip","city","location","editor_name","verified_on",*(key for key,_,_ in geo.TRAVEL_FIELDS)})
for _kind in ("destinations","gallery","attractions"):
    FIELDS[_kind].update({"photo_source","photo_license_url","photo_note","photo_title"})
REQUIRED = {
    "destinations": {"title", "hindi", "district", "category", "description"},
    "attractions": {"title", "destinationId", "category"},
    "gallery": {"title", "destinationId", "credit", "license", "location"},
    "businesses": {"title", "district", "location", "category"},
    "creators": {"title", "category"},
    "reels": {"title", "destinationId", "creator", "category", "source"},
    "ads": {"title", "advertiser", "category", "source"},
    "knowledge": {"title", "destinationId", "category", "description", "source"},
}
def record_media_ids(data):
    """All uploaded images in a draft or published revision, including legacy covers."""
    return {mid for mid in [data.get("mediaId"),*(data.get("mediaIds") or [])] if isinstance(mid,str) and re.fullmatch(r"[a-f0-9]{32}",mid)}

def normalize_public_mobile(value):
    value=re.sub(r"[\s()-]","",value)
    if not value: return ""
    if re.fullmatch(r"[6-9]\d{9}",value): value="+91"+value
    elif re.fullmatch(r"91[6-9]\d{9}",value): value="+"+value
    if not re.fullmatch(r"\+91[6-9]\d{9}",value): fail(422,"Enter a valid 10-digit Indian mobile number")
    return value

def validate_data(kind, data, db, actor=None, publish=False, direct_editorial=False):
    if kind not in TYPES or not isinstance(data, dict) or set(data) - FIELDS[kind]: fail(422, "Unknown record type or fields")
    out = {}
    for k, v in data.items():
        if k == "offers": v = offers(v)
        elif k == "mediaIds":
            if not isinstance(v,list) or len(v)>BUSINESS_PHOTO_LIMIT or any(not isinstance(mid,str) or not re.fullmatch(r"[a-f0-9]{32}",mid) for mid in v) or len(set(v))!=len(v):
                fail(422,"Choose up to six different business photographs")
        elif k in ("latitude", "longitude"):
            if v is None or (isinstance(v,str) and not v.strip()): v=None
            else:
                if isinstance(v,bool): fail(422,"Invalid coordinates")
                try: v = float(v)
                except (ValueError, TypeError): fail(422, "Invalid coordinates")
                if not -(90 if k == "latitude" else 180) <= v <= (90 if k == "latitude" else 180): fail(422, "Invalid coordinates")
        elif k in ("featured", "hidden"):
            if not isinstance(v, bool): fail(422, "Boolean required")
        else:
            v = clean(v, 2000 if k in {"description","description_hi"} else 800 if k in ("source", "image","website","portfolio","coordinate_source","visit_tip","photo_source","photo_license_url") else 300)
            if k in ("source", "image","website","portfolio","coordinate_source","photo_source","photo_license_url"): v = https(v)
            if k=="public_contact": v=normalize_public_mobile(v)
        out[k] = v
    if any(k not in out or out[k] == "" for k in REQUIRED[kind]): fail(422, "Complete required fields")
    if kind=="destinations":
        if (out.get("latitude") is None)!=(out.get("longitude") is None): fail(422,"Enter both coordinates or leave both empty")
        # Normalize missing pins to null, never an invented 0,0 location.
        out.setdefault("latitude",None);out.setdefault("longitude",None)
        if out.get("verified_on") and (not geo.checked_date(out["verified_on"]) or not geo.source_url(out)):
            fail(422,"Use a real source-check date (not in the future) and an HTTPS supporting source")
    if kind == "businesses":
        # A local catalogue picture must be one of this listing's own uploaded photos.
        for offer in out.get("offers",[]):
            if offer.get("bookable") and out.get("category") not in DATE_BOOKING_TYPES:
                fail(422,"Date bookings are only available for accommodation and vehicle hire")
            image=offer.get("image","")
            if image.startswith("/api/v1/media/") and image.rsplit("/",1)[-1] not in record_media_ids(out):
                fail(422,"Choose an existing business photo for this catalogue item")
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
    if "mediaIds" in out and (out.get("mediaId") or "")!=(out["mediaIds"][0] if out["mediaIds"] else ""):
        fail(422,"The first business photo must be the cover")
    if out.get("mediaId") and not re.fullmatch(r"[a-f0-9]{32}",out["mediaId"]): fail(422,"Invalid uploaded image")
    for mid in record_media_ids(out):
        m=db.get(Media,mid)
        if not m or (actor and actor.role!="admin" and m.owner_id!=actor.id): fail(422,"Media not available")
    if publish:
        # Direct editorial entries are first-party admin content. Attribution is
        # optional metadata rather than a second approval gate; preserve supplied values.
        admin_editorial=actor is not None and actor.role=="admin" and (kind=="attractions" or (kind=="destinations" and direct_editorial))
        if not admin_editorial and kind in {"destinations", "attractions", "gallery", "knowledge"} and not out.get("source"): fail(422, "Supporting source required")
        if kind == "gallery" and not (out.get("image") or out.get("mediaId")): fail(422, "Gallery image required")
        if not admin_editorial and (out.get("image") or out.get("mediaId")):
            if not out.get("credit") or not out.get("license") or re.search(r"unknown|pending|not confirmed", out["license"], re.I): fail(422, "Image credit and confirmed rights required")
    return out

def reserved_email(email):
    return not email or email.lower().endswith(".invalid")

def private_email(email):
    return "" if reserved_email(email) else email

def migrate_business_login_phones(engine):
    # Additive, idempotent migration. Never infer login identity from a public contact.
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        rows=db.scalars(select(VerifiedPhone).join(Account,Account.id==VerifiedPhone.account_id).where(Account.role=="business")).all()
        for v in rows:
            existing=db.get(BusinessLoginPhone,v.account_id)
            if existing:
                if existing.phone!=v.phone: raise RuntimeError("Conflicting business mobile identity; resolve before migration")
                continue
            if db.scalar(select(BusinessLoginPhone).where(BusinessLoginPhone.phone==v.phone)):
                raise RuntimeError("Duplicate business mobile identity; resolve before migration")
            db.add(BusinessLoginPhone(account_id=v.account_id,phone=v.phone))
        db.commit()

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
    factory = sessionmaker(engine, expire_on_commit=False,info={"payment_settings_secret":secret})
    @asynccontextmanager
    async def lifespan(app):
        # Explicit migration command for production; local dev/test bootstrap only.
        if os.getenv("APP_ENV") != "production": migrate_business_login_phones(engine)
        yield
        engine.dispose()
    app = FastAPI(title="MPGhoomo API", version="10.0", lifespan=lifespan, docs_url=None if os.getenv("APP_ENV") == "production" else "/docs", redoc_url=None)
    app.state.engine = engine
    app.state.factory = factory
    from starlette.middleware.gzip import GZipMiddleware
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)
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
        if not u or u.role not in (*ROLES,"admin"): fail(401, "Sign in required")
        st=db.get(AccountState,u.id)
        if st and st.suspended: fail(403,"Account suspended")
        if u.role=="admin" and os.getenv("APP_ENV")=="production" and not db.get(AdminMFA,u.id): fail(403,"Administrator MFA setup required")
        return u
    def admin(u: Account = Depends(actor)):
        if u.role != "admin": fail(403, "Administrator required")
        return u
    def account_mobile(db,u):
        login=db.get(BusinessLoginPhone,u.id) if u.role=="business" else None
        verified=db.get(VerifiedPhone,u.id)
        return login.phone if login else verified.phone if verified else ""
    def safe_user(u, db):
        return {"email_verified":bool(private_email(u.email) and (st:=db.get(AccountState,u.id)) and st.email_verified),"phone_verified":db.get(VerifiedPhone,u.id) is not None,"business_phone_required":business_phone_required(),"phone_configured":bool(web_config()),"id":u.id,"name":u.name,"email":private_email(u.email),"mobile":account_mobile(db,u),"role":u.role,"invite_code":u.invite_code,
                "referred_registrations":db.scalar(select(func.count()).select_from(Account).where(Account.referred_by == u.id))}
    def require_business_phone(db,u,allow_testing=False):
        if u.role=="business" and not db.get(VerifiedPhone,u.id) and (not allow_testing or business_phone_required()):
            fail(403,"Verify your mobile before managing a business")
    def require_mobile(value):
        phone=normalize_public_mobile(value)
        if not phone: fail(422,"Enter your 10-digit mobile number")
        return phone
    def reserve_mobile(db,u,phone):
        existing=db.get(BusinessLoginPhone,u.id)
        if existing:
            if existing.phone!=phone: fail(422,"Verify your registered mobile number")
            return
        if db.scalar(select(BusinessLoginPhone).where(BusinessLoginPhone.phone==phone)): fail(409,"Mobile number already registered. Sign in instead.")
        v=db.scalar(select(VerifiedPhone).where(VerifiedPhone.phone==phone))
        if v and v.account_id!=u.id: fail(409,"Mobile number already registered. Sign in instead.")
        db.add(BusinessLoginPhone(account_id=u.id,phone=phone))
        db.flush()
    def attach_phone(db,u,token,expected="",claims=None):
        firebase_uid,phone=claims or verified_claims(token,phone_verifier)
        if expected and phone!=expected: fail(422,"OTP must verify your registered mobile number")
        reserve_mobile(db,u,phone)
        if db.scalar(select(VerifiedPhone).where((VerifiedPhone.phone==phone)|(VerifiedPhone.firebase_uid==firebase_uid))): fail(409,"Mobile number already registered")
        db.add(VerifiedPhone(account_id=u.id,firebase_uid=firebase_uid,phone=phone,verified_at=now()))
    def password_valid(u,password):
        try: return PH.verify(u.password if u else DUMMY,password)
        except VerificationError: return False
    def clear_password_sessions(db,u):
        db.execute(delete(LoginSession).where(LoginSession.account_id==u.id))
        db.execute(delete(MailToken).where(MailToken.account_id==u.id,MailToken.purpose=="reset"))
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
        if not EMAIL.fullmatch(e) or reserved_email(e): fail(422,"Invalid email")
        return e
    def locked(db,id):
        r = db.scalar(select(Record).where(Record.id==id).with_for_update())
        if not r: fail(404,"Record not found")
        return r
    def owner(r,u):
        if u.role != "admin" and r.owner_id != u.id: fail(403,"Not your record")
    def private(r,db=None):
        result={"owner_id":r.owner_id,"id":r.id,"kind":r.kind,"status":r.status,"version":r.version,"data":r.draft,"published":r.published is not None,"review_note":r.review_note,"updated":r.updated}
        if r.kind in {"destinations","attractions"}:
            # Match the effective cover returned by the public catalogue, not
            # the current draft. The admin can distinguish unpublished photos.
            result["published_image"]=("/api/v1/media/"+r.published_media_id if r.published_media_id else r.published.get("image","")) if r.published is not None else ""
        if r.kind=="businesses":
            if db is not None:
                result["onboarding_due"]=onboarding.due(db,r)
                result["onboarding_ready"]=result["onboarding_due"] and onboarding.ready(r)
            result["published_bookable_ids"]=[o["id"] for o in (r.published or {}).get("offers",[]) if o.get("bookable") and o.get("available") and (r.published or {}).get("category") in DATE_BOOKING_TYPES]
        return result
    def public(r,db=None):
        data = dict(r.published)
        if r.published_media_id: data["image"] = "/api/v1/media/"+r.published_media_id
        result={"id":r.id,"kind":r.kind,"data":data,"inquiry_enabled":bool(r.owner_id and r.kind in {"businesses","creators"})}
        if r.kind=="businesses":
            data.setdefault("offers",[])
            result["inquiry_enabled"]=bool(r.owner_id and db is not None and active(db,r.owner_id))
            result["booking_enabled"]=bool(data.get("category") in DATE_BOOKING_TYPES and db is not None and r.owner_id and db.get(VerifiedPhone,r.owner_id) and active(db,r.owner_id))
        return result
    def audit(db,u,r,action,note=""):
        db.add(Audit(id=uid(),actor_id=u.id,record_id=r.id,action=action,version=r.version,at=now(),note=note))
    P="/api/v1"
    @app.get(P+"/health")
    def health(db: Session=Depends(db_dep)):
        db.execute(select(1))
        return {"status":"ok","version":"10.0"}
    @app.get(P+"/auth/phone-policy")
    def phone_policy():
        return {"required":business_phone_required(),"configured":bool(web_config())}
    @app.get(P+"/auth/phone-config")
    def phone_config():
        cfg=web_config()
        if not cfg: fail(503,"Firebase mobile verification is not configured")
        return cfg
    @app.post(P+"/auth/register",status_code=201)
    def register(x:Register,request:Request,response:Response,db:Session=Depends(db_dep)):
        throttle(db,"register:"+ip(request),12,3600)
        if x.role not in ROLES or not x.name.strip(): fail(422,"Invalid registration")
        email=email_value(x.email) if x.email.strip() or x.role!="business" else ""
        account_id=uid()
        # Keep the legacy NOT NULL/unique email column compatible. This is not an email address for login or delivery.
        if not email: email=account_id+"@phone-only.invalid"
        if (x.policy_version or os.getenv("APP_ENV")=="production") and x.policy_version!=legal.VERSION: fail(422,"Accept the current terms and privacy notice before registering")
        business=None
        mobile=""
        if x.role=="business":
            if business_phone_required() and not x.firebase_token: fail(422,"Mobile OTP verification required")
            claims=None
            if x.mobile.strip(): mobile=require_mobile(x.mobile)
            elif not x.firebase_token: fail(422,"Enter your 10-digit mobile number")
            if x.firebase_token:
                claims=verified_claims(x.firebase_token,phone_verifier)
                if mobile and mobile!=claims[1]: fail(422,"OTP must verify your registered mobile number")
                mobile=claims[1]
            throttle(db,"register-mobile:"+mobile,8,3600)
            if not x.business or set(x.business)!={"title","category","destinationId","location"}: fail(422,"Complete business type and destination")
            if x.business["category"] not in BUSINESS_TYPES: fail(422,"Choose a specific business type")
            dest_id=x.business["destinationId"]
            if not isinstance(dest_id,str) or not dest_id: fail(422,"Select a destination")
            dest=db.get(Record,dest_id)
            if not dest or dest.kind!="destinations" or not dest.published: fail(422,"Select a published destination")
            business=validate_data("businesses",{**x.business,"district":dest.published["district"],"offers":[]},db,publish=True)
        elif x.business is not None or x.firebase_token or x.mobile: fail(422,"Business fields only allowed for business registration")
        ref=db.scalar(select(Account).where(Account.invite_code==x.via)) if INVITE.fullmatch(x.via) else None
        u=Account(id=account_id,email=email,password=PH.hash(x.password),name=x.name.strip(),role=x.role,invite_code=secrets.token_hex(12),referred_by=ref.id if ref else None,created=now())
        db.add(u)
        try:
            db.flush()
            if x.policy_version==legal.VERSION: db.add(PolicyAcceptance(account_id=u.id,version=legal.VERSION,accepted_at=now()))
            if business is not None:
                if x.firebase_token: attach_phone(db,u,x.firebase_token,mobile,claims)
                else: reserve_mobile(db,u,mobile)
                r=Record(id=uid(),kind="businesses",owner_id=u.id,status="draft",version=1,draft=business,published=None,updated=now(),review_note="")
                db.add(r); audit(db,u,r,"create")
            start_session(db,u,response,request)
        except IntegrityError: db.rollback(); fail(409,"Unable to register with these details")
        if private_email(u.email) and mailer.enabled(): token_mail(db,u,"verify")
        return safe_user(u,db)
    @app.post(P+"/auth/verify-phone")
    def verify_phone(x:PhoneProof,request:Request,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        if u.role!="business": fail(403,"Business account required")
        if db.get(VerifiedPhone,u.id): fail(409,"Mobile already verified")
        throttle(db,"phone:"+u.id,8)
        try:
            # Serialize two concurrent attempts to link/verify the same legacy account.
            db.scalar(select(Account).where(Account.id==u.id).with_for_update())
            if db.get(VerifiedPhone,u.id): fail(409,"Mobile already verified")
            attach_phone(db,u,x.firebase_token,account_mobile(db,u)); db.commit()
        except IntegrityError: db.rollback(); fail(409,"Mobile number already registered")
        return safe_user(u,db)
    @app.post(P+"/auth/link-business-mobile")
    def link_business_mobile(x:LinkBusinessPhone,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        if u.role!="business": fail(403,"Business account required")
        throttle(db,"link-mobile:"+u.id,8,3600)
        u=db.scalar(select(Account).where(Account.id==u.id).with_for_update())
        if not password_valid(u,x.password): fail(401,"Incorrect password")
        phone=require_mobile(x.mobile)
        if account_mobile(db,u) and account_mobile(db,u)!=phone: fail(409,"A different mobile is already linked. Contact support.")
        if business_phone_required() and not x.firebase_token and not db.get(VerifiedPhone,u.id): fail(422,"Mobile OTP verification required")
        try:
            if x.firebase_token and not db.get(VerifiedPhone,u.id): attach_phone(db,u,x.firebase_token,phone)
            else: reserve_mobile(db,u,phone)
            db.commit()
        except IntegrityError: db.rollback();fail(409,"Mobile number already registered")
        return safe_user(u,db)
    def login_account(x,request,response,db,administrator=False):
        throttle(db,"login-ip:"+ip(request),60)
        if bool(x.email.strip())==bool(x.mobile.strip()): fail(422,"Enter one email or mobile number")
        if administrator and x.mobile: fail(422,"Administrator email required")
        identifier=require_mobile(x.mobile) if x.mobile else email_value(x.email)
        throttle(db,"login-account:"+identifier,12)
        if x.mobile:
            identity=db.scalar(select(BusinessLoginPhone).where(BusinessLoginPhone.phone==identifier))
            # Legacy verified identities remain usable if encountered before backfill.
            verified=None if identity else db.scalar(select(VerifiedPhone).where(VerifiedPhone.phone==identifier))
            u=db.get(Account,(identity or verified).account_id) if identity or verified else None
            if u and u.role!="business": u=None
        else: u=db.scalar(select(Account).where(Account.email==identifier))
        valid=password_valid(u,x.password)
        if not u or not valid or u.role not in (*ROLES,"admin") or (u.role=="admin")!=administrator: fail(401,"Invalid email, mobile number or password")
        st=db.get(AccountState,u.id)
        if st and st.suspended: fail(403,"Account suspended")
        if u.role=="admin":
            mfa=db.scalar(select(AdminMFA).where(AdminMFA.account_id==u.id).with_for_update())
            if mfa:
                counter=verify_code(secret,mfa.encrypted_secret,x.otp,mfa.last_counter)
                if counter is None: fail(401,"Invalid or already used administrator OTP")
                mfa.last_counter=counter
            elif os.getenv("APP_ENV")=="production": fail(403,"Administrator MFA setup required. Contact the server operator.")
        if PH.check_needs_rehash(u.password): u.password=PH.hash(x.password)
        start_session(db,u,response,request)
        return safe_user(u,db)
    @app.post(P+"/auth/login")
    def login(x:Login,request:Request,response:Response,db:Session=Depends(db_dep)):
        return login_account(x,request,response,db)
    @app.post(P+"/auth/admin/login")
    def admin_login(x:Login,request:Request,response:Response,db:Session=Depends(db_dep)):
        return login_account(x,request,response,db,administrator=True)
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
        return [public(r,db) for r in rows]
    @app.get(P+"/public/{kind}/{id}")
    def detail(kind:str,id:str,db:Session=Depends(db_dep)):
        r=db.get(Record,id)
        if kind=="ads" or not r or r.kind!=kind or r.published is None: fail(404,"Not published")
        return public(r,db)
    @app.get(P+"/records")
    def records(limit:int=500,offset:int=0,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        q=select(Record).order_by(Record.updated.desc(),Record.id).offset(max(0,offset)).limit(min(max(1,limit),500))
        if u.role!="admin": q=q.where(Record.owner_id==u.id)
        return [private(r,db) for r in db.scalars(q)]
    def direct_editorial_save(u,kind,requested):
        if requested and (u.role!="admin" or kind not in {"destinations","attractions"}):
            fail(403,"Direct publication is available only for administrator destinations and attractions")
        return u.role=="admin" and (kind=="attractions" or (kind=="destinations" and requested))
    def publish_admin_editorial(db,u,r):
        # Role and full revision validation have already succeeded.
        r.published=dict(r.draft)
        r.published_media_id=r.draft.get("mediaId") or None
        r.published_destination_id=r.draft.get("destinationId") or None
        r.status="approved";r.review_note="";r.updated=now()
        audit(db,u,r,"publish","Direct administrator "+r.kind+" publication")
    @app.post(P+"/records",status_code=201)
    def create(x:Draft,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u,allow_testing=True)
        if u.role!="admin" and x.kind not in OWNER_TYPES.get(u.role,set()): fail(403,"Role cannot create this record")
        throttle(db,"create:"+u.id,60,3600)
        direct=direct_editorial_save(u,x.kind,x.publish_now)
        data=validate_data(x.kind,x.data,db,u,publish=direct,direct_editorial=direct)
        r=Record(id=uid(),kind=x.kind,owner_id=u.id,status="draft",version=1,draft=data,published=None,updated=now(),review_note="")
        db.add(r); audit(db,u,r,"create")
        if direct: publish_admin_editorial(db,u,r)
        db.commit()
        return private(r)
    @app.put(P+"/records/{id}")
    def edit(id:str,x:Edit,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u,allow_testing=True)
        r=locked(db,id); owner(r,u)
        if r.version!=x.version: fail(409,"Record changed; reload")
        direct=direct_editorial_save(u,r.kind,x.publish_now)
        if r.status=="archived" and not direct: fail(409,"Reopen archived record first")
        data=dict(x.data)
        if r.kind=="businesses" and "offers" not in data and "offers" in r.draft: data["offers"]=r.draft["offers"]
        r.draft=validate_data(r.kind,data,db,u,publish=direct,direct_editorial=direct); r.status="draft"; r.version+=1; r.updated=now(); r.review_note=""
        audit(db,u,r,"edit")
        if direct: publish_admin_editorial(db,u,r)
        db.commit(); return private(r)
    def submit_business_listing(x:BusinessListing,u,db,id=None):
        if u.role!="business": fail(403,"Business account required")
        require_business_phone(db,u,allow_testing=True)
        throttle(db,"business-submit:"+u.id,30,3600)
        r=None
        if id is not None:
            r=locked(db,id);owner(r,u)
            if r.kind!="businesses": fail(404,"Business listing not found")
            if x.version!=r.version: fail(409,"Listing changed; reopen it before submitting")
            if r.status=="archived": fail(409,"This listing is archived. Contact support.")
        elif x.version is not None: fail(422,"New listing must not include a version")
        d=db.get(Record,x.destinationId)
        if not d or d.kind!="destinations" or not d.published: fail(422,"Select a published destination")
        if x.photo_ids and not x.photo_permission: fail(422,"Confirm permission to use your business photos")
        old=dict(r.draft) if r else {}
        changes=x.model_dump(exclude={"version","photo_ids","photo_permission"})
        changes["district"]=d.published["district"]
        data={"offers":[],**old,**changes,"mediaIds":x.photo_ids,"mediaId":x.photo_ids[0] if x.photo_ids else ""}
        if x.photo_ids:
            data.update(image="",credit="Submitted by "+x.title.strip(),license="Business submitter confirms permission for MPGhoomo display")
        elif record_media_ids(old):
            data.update(image="",credit="",license="")
        # Detaching a profile photo also detaches any draft catalogue reference to it.
        if "offers" in data:
            data["offers"]=[{**o,"image":"","credit":"","license":""} if o.get("image","").startswith("/api/v1/media/") and o["image"].rsplit("/",1)[-1] not in x.photo_ids else o for o in data["offers"]]
        data=validate_data("businesses",data,db,u,publish=True)
        if r is None:
            r=Record(id=uid(),kind="businesses",owner_id=u.id,status="draft",version=1,draft=data,published=None,updated=now(),review_note="")
            db.add(r);audit(db,u,r,"create")
        else:
            r.draft=data;r.status="draft";r.version+=1;r.updated=now();r.review_note=""
            audit(db,u,r,"edit")
        db.flush()
        if onboarding.due(db,r):
            r.status="draft";r.review_note=onboarding.NOTE;r.version+=1;r.updated=now()
            audit(db,u,r,"payment_pending","Business details saved; onboarding fee required")
        else:
            r.status="review";r.review_note="";r.version+=1;r.updated=now()
            audit(db,u,r,"submit","Business details submitted for approval")
        db.commit();return private(r,db)

    @app.post(P+"/business-listings",status_code=201)
    def create_business_listing(x:BusinessListing,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        return submit_business_listing(x,u,db)

    @app.put(P+"/business-listings/{id}")
    def update_business_listing(id:str,x:BusinessListing,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        return submit_business_listing(x,u,db,id)

    @app.put(P+"/business-listings/{id}/catalogue")
    def business_catalogue(id:str,x:BusinessCatalogue,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        if u.role!="business": fail(403,"Business account required")
        require_business_phone(db,u,allow_testing=True)
        throttle(db,"business-catalogue:"+u.id,100,3600)
        r=locked(db,id);owner(r,u)
        if r.kind!="businesses": fail(404,"Business listing not found")
        if r.version!=x.version: fail(409,"Listing changed; reload and try again")
        if r.status=="archived": fail(409,"This listing is archived. Contact support.")
        # A catalogue update cannot alter the business profile or bypass review.
        # New registration drafts and rejected profiles still need their details completed.
        queued=(r.status in {"review","approved"} or (r.published is not None and r.status=="draft")) and not onboarding.due(db,r)
        data=validate_data("businesses",{**r.draft,"offers":x.offers},db,u,publish=queued)
        if data==r.draft: return private(r)
        r.draft=data;r.version+=1;r.updated=now()
        audit(db,u,r,"catalogue_edit")
        if queued:
            r.status="review";r.review_note=""
            audit(db,u,r,"submit","Catalogue changes submitted for approval")
        db.commit();return private(r)

    @app.post(P+"/records/{id}/decision")
    def decide(id:str,x:Decision,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        require_business_phone(db,u,allow_testing=True)
        r=locked(db,id); owner(r,u)
        if r.version!=x.version: fail(409,"Record changed; reload")
        a=x.action
        if a!="submit" and u.role!="admin": fail(403,"Administrator decision required")
        # Existing pending/draft attractions can also be published through a
        # legacy admin client without the submit -> approve -> publish sequence.
        if u.role=="admin" and r.kind=="attractions" and a in {"submit","approve","publish"}:
            if r.status=="archived":fail(409,"Save & publish to restore an archived attraction")
            r.draft=validate_data(r.kind,r.draft,db,u,publish=True)
            r.version+=1
            publish_admin_editorial(db,u,r)
            db.commit();return private(r)
        if a in {"submit","approve","publish"} and onboarding.due(db,r): fail(402,"₹249 onboarding payment must be verified before review or publication")
        if a in {"approve","publish"} and r.owner_id and db.get(DeletedAccount,r.owner_id): fail(409,"Deleted account listing cannot be published")
        unverified_business_listing=False
        if a in {"approve","publish"} and r.kind=="businesses" and r.owner_id:
            creator=db.get(Account,r.owner_id)
            if creator and creator.role=="business" and not db.get(VerifiedPhone,creator.id):
                # Editorial approval is an administrator decision, independent of SMS verification.
                unverified_business_listing=True
        allowed={"submit":{"draft","rejected"},"approve":{"review"},"reject":{"review"},"publish":{"approved"},"archive":{"draft","review","approved","rejected"},"reopen":{"archived","rejected"}}
        if a not in allowed or r.status not in allowed[a]: fail(409,"Invalid review transition")
        if a in {"reject","archive"} and not x.note.strip(): fail(422,"Reason required")
        if a in {"submit","approve","publish"}: validate_data(r.kind,r.draft,db,u,a in {"approve","publish"})
        if a=="archive" and r.kind=="destinations" and db.scalar(select(func.count()).select_from(Record).where(Record.published_destination_id==r.id)): fail(409,"Archive published dependent records first")
        # Businesses have a single editorial approval/publication step.
        publish_now=a=="publish" or (a=="approve" and r.kind=="businesses")
        if a=="publish" and r.kind=="businesses" and r.published==r.draft:
            return private(r)  # Backwards-compatible retry; preserve the approval note.
        if publish_now:
            if r.kind=="ads":
                bills=list(db.scalars(select(Order).where(Order.record_id==r.id,Order.kind=="ad")))
                if bills and max(bills,key=lambda x:(x.created,x.id)).status not in {"paid","completed"}: fail(409,"Advertising invoice must be paid before publication")
            r.published=dict(r.draft); r.published_media_id=r.draft.get("mediaId") or None; r.published_destination_id=r.draft.get("destinationId") or None
        if a=="archive": r.published=None; r.published_media_id=None; r.published_destination_id=None
        r.status={"submit":"review","approve":"approved","reject":"rejected","publish":"approved","archive":"archived","reopen":"draft"}[a]
        r.review_note=x.note.strip(); r.version+=1; r.updated=now(); audit(db,u,r,a,r.review_note)
        if a=="approve" and publish_now: audit(db,u,r,"publish","Published automatically on business approval")
        if unverified_business_listing: audit(db,u,r,"manual_business_review","Administrator "+a+" without SMS verification; mobile remains unverified.")
        if r.owner_id and r.owner_id!=u.id:
            notify(db,r.owner_id,"Listing live" if publish_now else "Listing review",r.draft.get("title","Listing")+(" is now live" if publish_now else " · "+a),"/live/#workspace")
        db.commit(); return private(r)
    def admin_event(db,u,target,action,note=""):
        db.add(AdminEvent(id=uid(),actor_id=u.id,target=target,action=action,note=note,at=now()))
    def account_state(db,id):
        st=db.get(AccountState,id)
        if not st:
            st=AccountState(account_id=id,suspended=False,email_verified=False,reason="")
            db.add(st)
        return st
    def active(db,id):
        st=db.get(AccountState,id)
        return not (st and st.suspended)
    @app.post(P+"/admin/bulk-destinations",status_code=201)
    def bulk_destinations(x:BulkDestinations,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        throttle(db,"bulk:"+u.id,10,3600)
        result=[]
        for i,raw in enumerate(x.rows,1):
            try: data=validate_data("destinations",raw,db,u)
            except HTTPException as e: fail(422,f"Row {i}: {e.detail}")
            r=Record(id=uid(),kind="destinations",owner_id=u.id,status="draft",version=1,draft=data,published=None,updated=now(),review_note="")
            db.add(r);audit(db,u,r,"import");result.append(r.id)
        admin_event(db,u,"destinations","bulk-import",str(len(result))+" drafts");db.commit()
        return {"count":len(result),"ids":result}
    @app.get(P+"/admin/users")
    def users(q:str="",limit:int=100,offset:int=0,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        stmt=select(Account).where(Account.role!=GUEST_ENTRY_ROLE)
        if q.strip():
            search=q.strip()[:100]; digits=re.sub(r"[^0-9]","",search)
            mobile_match=Account.id.in_(select(BusinessLoginPhone.account_id).where(BusinessLoginPhone.phone.contains(digits,autoescape=True))) if digits and re.fullmatch(r"[0-9+() -]+",search) else False
            stmt=stmt.where((Account.email.contains(search,autoescape=True))|(Account.name.contains(search,autoescape=True))|mobile_match)
        rows=db.scalars(stmt.order_by(Account.created.desc(),Account.id).offset(max(0,offset)).limit(min(max(1,limit),100)))
        out=[]
        for x in rows:
            st=db.get(AccountState,x.id)
            out.append({"id":x.id,"name":x.name,"email":private_email(x.email),"mobile":account_mobile(db,x),"role":x.role,"created":x.created,"suspended":bool(st and st.suspended),"email_verified":bool(st and st.email_verified),"phone_verified":db.get(VerifiedPhone,x.id) is not None})
        return out
    @app.put(P+"/admin/users/{id}")
    def user_decision(id:str,x:AccountDecision,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        target=db.scalar(select(Account).where(Account.id==id).with_for_update())
        if not target: fail(404,"Account not found")
        if target.role in {"admin",GUEST_ENTRY_ROLE}: fail(403,"Protected accounts are managed through the protected CLI")
        if db.get(DeletedAccount,id): fail(409,"Deleted account cannot be restored")
        if not x.note.strip(): fail(422,"Reason required")
        st=account_state(db,id);st.suspended=x.suspended;st.reason=x.note.strip()
        if x.suspended: db.execute(delete(LoginSession).where(LoginSession.account_id==id))
        admin_event(db,u,id,"suspend" if x.suspended else "activate",st.reason);db.commit()
        return {"ok":True}
    @app.get(P+"/admin/operations")
    def operations(u:Account=Depends(admin),db:Session=Depends(db_dep)):
        return [{"id":x.id,"actor_id":x.actor_id,"target":x.target,"action":x.action,"note":x.note,"at":x.at} for x in db.scalars(select(AdminEvent).order_by(AdminEvent.at.desc(),AdminEvent.id).limit(200))]
    defaults={"name":"MPGhoomo","tagline":"Feel Madhya Pradesh.","hindi":"घूमो दिल से.","contact_email":"","contact_phone":"","contact_whatsapp":"","logo":"","hero_ids":[],"districts":[],"towns":[],"operator_name":"","operator_address":""}
    def settings_data(db):
        st=db.get(SiteSetting,"site")
        stored=st.value if st else {}
        return {k:stored.get(k,v) for k,v in defaults.items()}
    @app.get(P+"/public-settings")
    def site_settings(db:Session=Depends(db_dep)): return settings_data(db)
    @app.put(P+"/admin/settings")
    def set_settings(x:SettingInput,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        if set(x.data)-set(defaults): fail(422,"Unknown setting")
        d={**settings_data(db),**x.data}
        for k,n in [("name",80),("tagline",180),("hindi",180),("contact_email",254),("logo",800),("operator_name",160),("operator_address",500)]:
            d[k]=clean(d[k],n)
        if not d["name"]: fail(422,"Site name required")
        if d["contact_email"] and not EMAIL.fullmatch(d["contact_email"]): fail(422,"Invalid contact email")
        for k in ("contact_phone","contact_whatsapp"):
            d[k]=normalize_public_mobile(clean(d[k],30))
        if d["logo"]=="/api/v1/site-logo":
            if not db.get(SiteSetting,"site_logo"):fail(422,"Upload a logo first")
        else:d["logo"]=https(d["logo"])
        for k,maxlen in [("hero_ids",8),("districts",100),("towns",500)]:
            if not isinstance(d[k],list) or len(d[k])>maxlen: fail(422,"Invalid list")
            d[k]=list(dict.fromkeys(clean(v,100) for v in d[k] if v))
        for id in d["hero_ids"]:
            r=db.get(Record,id)
            if not r or r.kind!="destinations" or r.published is None: fail(422,"Hero must link to a published destination")
        st=db.get(SiteSetting,"site")
        if st: st.value=d
        else: db.add(SiteSetting(key="site",value=d))
        admin_event(db,u,"site","settings");db.commit();return d
    @app.post(P+"/admin/site-logo",status_code=201)
    async def upload_site_logo(request:Request,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        throttle(db,"site-logo:"+u.id,12,3600)
        if not accepts_content_type(request.headers.get("content-type","")):fail(415,"Use "+FORMAT_LABEL)
        data=bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data)>IMAGE_LIMIT:fail(413,"Logo exceeds 3 MB")
        try:
            with Image.open(io.BytesIO(data),formats=UPLOAD_IMAGE_FORMATS) as im:
                if im.format not in UPLOAD_IMAGE_FORMATS or im.width*im.height>12_000_000:fail(422,"Invalid logo image")
                im=ImageOps.exif_transpose(im).convert("RGBA")
                im.thumbnail((1200,480))
                buf=io.BytesIO();im.save(buf,format="PNG",optimize=True)
        except (OSError,ValueError,Image.DecompressionBombError):fail(422,"Invalid logo image")
        st=db.get(SiteSetting,"site_logo")
        value={"png":base64.b64encode(buf.getvalue()).decode()}
        if st:st.value=value
        else:db.add(SiteSetting(key="site_logo",value=value))
        d=settings_data(db);d["logo"]="/api/v1/site-logo"
        st=db.get(SiteSetting,"site")
        if st:st.value=d
        else:db.add(SiteSetting(key="site",value=d))
        admin_event(db,u,"site","logo-upload");db.commit()
        return {"logo":d["logo"]}
    @app.get(P+"/site-logo")
    def site_logo(db:Session=Depends(db_dep)):
        st=db.get(SiteSetting,"site_logo")
        if not st or settings_data(db)["logo"]!="/api/v1/site-logo":fail(404,"Logo not configured")
        return Response(base64.b64decode(st.value["png"]),media_type="image/png")
    def adsense_config():
        publisher=os.getenv("ADSENSE_PUBLISHER","")
        slot=os.getenv("ADSENSE_SLOT","")
        return {"publisher":publisher if re.fullmatch(r"pub-\d{16}",publisher) else "","slot":slot if re.fullmatch(r"\d{6,20}",slot) else "","enabled":os.getenv("ADSENSE_ENABLED")=="1" and os.getenv("ADSENSE_SITE_APPROVED")=="1" and os.getenv("ADSENSE_CMP_READY")=="1" and bool(re.fullmatch(r"pub-\d{16}",publisher) and re.fullmatch(r"\d{6,20}",slot))}
    @app.get(P+"/public-ad-config")
    def public_ad_config(db:Session=Depends(db_dep)):
        cfg=adsense_config();settings=settings_data(db)
        cfg["enabled"]=cfg["enabled"] and all(settings.get(k) for k in ("operator_name","operator_address","contact_email")) and bool(db.scalar(select(func.count()).select_from(Record).where(Record.kind=="destinations",Record.published.is_not(None))))
        return cfg
    @app.api_route("/ads.txt",methods=["GET","HEAD"],include_in_schema=False)
    def ads_txt():
        publisher=adsense_config()["publisher"]
        return Response(("google.com, "+publisher+", DIRECT, f08c47fec0942fa0\n") if publisher else "",media_type="text/plain")
    def legal_handler(slug):
        def page(db:Session=Depends(db_dep)):
            return legal.render(origin,settings_data(db),slug)
        return page
    for slug in legal.PAGES:
        app.add_api_route("/"+slug+".html",legal_handler(slug),methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False,name="trust_"+slug)
    @app.post(P+"/support",status_code=201)
    def support_request(x:SupportInput,request:Request,db:Session=Depends(db_dep)):
        throttle(db,"support-ip:"+ip(request),8,3600)
        if not x.consent or x.topic not in legal.TOPICS: fail(422,"Choose a topic and consent to support processing")
        email=email_value(x.email)
        throttle(db,"support-email:"+email,4,3600)
        message=clean(x.message,2000)
        if len(message)<10: fail(422,"Enter at least ten characters")
        row=SupportTicket(id=uid(),email=email,topic=x.topic,message=message,status="open",created=now(),closed=0)
        db.add(row);db.commit();return {"id":row.id,"status":"received"}
    @app.get(P+"/admin/support")
    def support_inbox(status:str="open",limit:int=100,offset:int=0,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        if status not in {"open","closed","all"}: fail(422,"Invalid support filter")
        q=select(SupportTicket)
        if status!="all": q=q.where(SupportTicket.status==status)
        rows=db.scalars(q.order_by(SupportTicket.created.desc(),SupportTicket.id).offset(max(0,offset)).limit(min(max(1,limit),100)))
        return [{"id":r.id,"email":r.email,"topic":r.topic,"message":r.message,"status":r.status,"created":r.created,"closed":r.closed} for r in rows]
    @app.put(P+"/admin/support/{id}")
    def support_decision(id:str,x:SupportDecision,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        r=db.scalar(select(SupportTicket).where(SupportTicket.id==id).with_for_update())
        if not r: fail(404,"Support request not found")
        r.status="closed" if x.closed else "open";r.closed=now() if x.closed else 0
        admin_event(db,u,id,"support-"+r.status);db.commit();return {"ok":True}
    @app.get(P+"/admin/ad-readiness")
    def ad_readiness(u:Account=Depends(admin),db:Session=Depends(db_dep)):
        settings=settings_data(db);cfg=adsense_config()
        counts={k:db.scalar(select(func.count()).select_from(Record).where(Record.kind==k,Record.published.is_not(None))) for k in ("destinations","attractions","gallery","knowledge","reels")}
        return {"operator_configured":all(settings.get(k) for k in ("operator_name","operator_address","contact_email")),"publisher_configured":bool(cfg["publisher"]),"slot_configured":bool(cfg["slot"]),"approval_confirmed":os.getenv("ADSENSE_SITE_APPROVED")=="1","cmp_configured":os.getenv("ADSENSE_CMP_READY")=="1","ads_enabled":cfg["enabled"],"published":counts,"trust_pages":len(legal.PAGES)}
    @app.get(P+"/public-ads")
    def public_ads(placement:str="Homepage banner",destination_id:str="",db:Session=Depends(db_dep)):
        if placement not in {"Homepage banner","Destination page","Local directory","Creator feed"}: fail(422,"Unknown placement")
        today=date.today().isoformat()
        rows=db.scalars(select(Record).where(Record.kind=="ads",Record.published.is_not(None)).order_by(Record.id).limit(500)).all()
        def settled(r):
            bills=list(db.scalars(select(Order).where(Order.record_id==r.id,Order.kind=="ad").order_by(Order.created.desc(),Order.id.desc()).limit(1)))
            return not bills or bills[0].status in {"paid","completed"}
        return [public(r,db) for r in rows if settled(r) and r.published.get("category")==placement and (not r.published.get("destinationId") or r.published.get("destinationId")==destination_id) and (not r.published.get("start") or r.published["start"]<=today) and (not r.published.get("end") or r.published["end"]>=today)][:8]
    @app.get(P+"/catalog")
    def catalog(db:Session=Depends(db_dep)):
        # Single consistent published snapshot. Never include draft revisions, private IDs or ad records.
        rows=db.scalars(select(Record).where(Record.published.is_not(None),Record.kind!="ads").order_by(Record.kind,Record.id).limit(5001)).all()
        if len(rows)>5000: fail(503,"Catalog exceeds snapshot limit; use paginated public endpoints")
        return {"records":[public(r,db) for r in rows],"settings":settings_data(db),"events":festivals.public_events(db)}
    def token_mail(db,u,purpose):
        if not private_email(u.email): return False
        token=secrets.token_urlsafe(40)
        db.execute(delete(MailToken).where(MailToken.account_id==u.id,MailToken.purpose==purpose))
        db.add(MailToken(token_hash=digest(token),account_id=u.id,purpose=purpose,expires=now()+1800));db.commit()
        if not mailer.send_link(u.email,purpose,token,origin):
            db.execute(delete(MailToken).where(MailToken.token_hash==digest(token)));db.commit()
            return False
        return True
    @app.post(P+"/auth/request-email-verification")
    def request_verify(request:Request,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        throttle(db,"verify-email:"+u.id,4,3600)
        if not private_email(u.email): fail(422,"No email address added to this account")
        if not mailer.enabled(): fail(503,"Email delivery not configured")
        if not token_mail(db,u,"verify"): fail(503,"Email delivery unavailable")
        return {"ok":True}
    def redeem(db,token,purpose):
        r=db.scalar(select(MailToken).where(MailToken.token_hash==digest(token)).with_for_update())
        if not r or r.purpose!=purpose or r.expires<=now(): fail(400,"Invalid or expired link")
        u=db.get(Account,r.account_id)
        if not u or u.role==GUEST_ENTRY_ROLE or not private_email(u.email) or not active(db,u.id): fail(400,"Invalid or expired link")
        db.delete(r)
        return u
    @app.post(P+"/auth/verify-email")
    def verify_email(x:EmailToken,db:Session=Depends(db_dep)):
        u=redeem(db,x.token,"verify")
        account_state(db,u.id).email_verified=True;db.commit();return {"ok":True}
    @app.post(P+"/auth/forgot-password")
    def forgot(x:EmailRequest,request:Request,db:Session=Depends(db_dep)):
        throttle(db,"reset-ip:"+ip(request),10,3600)
        email=email_value(x.email)
        throttle(db,"reset-email:"+email,4,3600)
        if not mailer.enabled(): fail(503,"Email delivery not configured")
        u=db.scalar(select(Account).where(Account.email==email))
        if u and u.role!=GUEST_ENTRY_ROLE and active(db,u.id): token_mail(db,u,"reset")
        return {"ok":True}
    @app.post(P+"/auth/reset-password")
    def reset(x:ResetPassword,db:Session=Depends(db_dep)):
        u=redeem(db,x.token,"reset")
        u.password=PH.hash(x.password)
        account_state(db,u.id).email_verified=True
        db.execute(delete(LoginSession).where(LoginSession.account_id==u.id))
        db.execute(delete(MailToken).where(MailToken.account_id==u.id,MailToken.purpose=="reset"))
        db.commit();return {"ok":True}
    @app.post(P+"/auth/reset-mobile-password")
    def reset_mobile_password(x:MobileReset,request:Request,db:Session=Depends(db_dep)):
        throttle(db,"mobile-reset-ip:"+ip(request),10,3600)
        phone=require_mobile(x.mobile)
        throttle(db,"mobile-reset:"+phone,4,3600)
        firebase_uid,proved,auth_time=verified_claims(x.firebase_token,phone_verifier,include_auth_time=True)
        if proved!=phone: fail(401,"Mobile verification does not match")
        v=db.scalar(select(VerifiedPhone).where(VerifiedPhone.phone==phone,VerifiedPhone.firebase_uid==firebase_uid))
        if not v: fail(400,"Mobile recovery is not available for this account. Contact support.")
        u=db.scalar(select(Account).where(Account.id==v.account_id).with_for_update())
        if not u or u.role!="business" or not active(db,u.id) or account_mobile(db,u)!=phone:
            fail(400,"Mobile recovery is not available for this account. Contact support.")
        # Consume one verified authentication event, not merely one refreshable ID token.
        proof_key=digest(firebase_uid+":"+phone+":"+str(auth_time))
        if db.get(UsedPhoneReset,proof_key): fail(400,"Request a new OTP to reset your password")
        db.add(UsedPhoneReset(token_hash=proof_key,expires=now()+86400))
        u.password=PH.hash(x.password);clear_password_sessions(db,u)
        try: db.commit()
        except IntegrityError: db.rollback();fail(400,"Request a new OTP to reset your password")
        return {"ok":True}
    @app.post(P+"/auth/change-password")
    def change_password(x:ChangePassword,response:Response,request:Request,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        if u.role!="business": fail(403,"Business account required")
        throttle(db,"change-password:"+u.id,8,3600)
        u=db.scalar(select(Account).where(Account.id==u.id).with_for_update())
        if not password_valid(u,x.current_password): fail(401,"Incorrect password")
        u.password=PH.hash(x.password);clear_password_sessions(db,u)
        start_session(db,u,response,request)
        return {"ok":True}
    @app.get(P+"/creators/{id}/followers")
    def follower_count(id:str,db:Session=Depends(db_dep)):
        r=db.get(Record,id)
        if not r or r.kind!="creators" or r.published is None: fail(404,"Creator not found")
        return {"count":db.scalar(select(func.count()).select_from(CreatorFollow).where(CreatorFollow.creator_id==id))}
    @app.get(P+"/following")
    def following(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        return [public(r,db) for r in db.scalars(select(Record).join(CreatorFollow,CreatorFollow.creator_id==Record.id).where(CreatorFollow.account_id==u.id,Record.kind=="creators",Record.published.is_not(None)).limit(500))]
    @app.put(P+"/following/{id}")
    def follow(id:str,x:FollowInput,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        db.scalar(select(Account).where(Account.id==u.id).with_for_update())
        r=db.get(Record,id)
        if not r or r.kind!="creators" or r.published is None: fail(404,"Creator not found")
        f=db.get(CreatorFollow,(u.id,id))
        if x.following and not f:
            if db.scalar(select(func.count()).select_from(CreatorFollow).where(CreatorFollow.account_id==u.id))>=500: fail(409,"Following limit reached")
            db.add(CreatorFollow(account_id=u.id,creator_id=id))
        elif not x.following and f: db.delete(f)
        db.commit();return {"following":x.following}
    @app.post(P+"/suggestions",status_code=201)
    def suggest(x:SuggestionInput,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        throttle(db,"suggest:"+u.id,10,86400)
        d={k:clean(v,1500 if k=="description" else 800) for k,v in x.model_dump().items()}
        if not all(d[k] for k in ("title","district","location","description")): fail(422,"Complete suggestion details")
        d["source"]=https(d["source"])
        r=Suggestion(id=uid(),author_id=u.id,**d,status="review",note="",created=now());db.add(r);db.commit()
        return {"id":r.id,"status":r.status}
    def suggestion_json(r,db):
        details=db.get(SuggestionDetails,r.id)
        return {"id":r.id,"title":r.title,"district":r.district,"location":r.location,"description":r.description,"source":r.source,"status":r.status,"note":r.note,"created":r.created,"entry":bool(details),"published_id":details.published_id if details else None}
    @app.get(P+"/suggestions")
    def my_suggestions(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        return [suggestion_json(r,db) for r in db.scalars(select(Suggestion).where(Suggestion.author_id==u.id).order_by(Suggestion.created.desc()).limit(100))]
    @app.get(P+"/admin/suggestions")
    def suggestions(status:str="all",offset:int=0,limit:int=100,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        if status not in {"all","review","published","rejected","accepted"}: fail(422,"Invalid entry status")
        q=select(Suggestion)
        if status!="all": q=q.where(Suggestion.status==status)
        return [suggestion_json(r,db) for r in db.scalars(q.order_by(Suggestion.created.desc(),Suggestion.id).offset(max(0,offset)).limit(min(max(1,limit),100)))]
    @app.put(P+"/admin/suggestions/{id}")
    def suggestion_decision(id:str,x:SuggestionDecision,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        r=db.get(Suggestion,id)
        if not r: fail(404,"Suggestion not found")
        if db.get(SuggestionDetails,id): fail(409,"Review this full entry using the entry review form")
        if x.status not in {"accepted","rejected"} or not x.note.strip(): fail(422,"Decision and note required")
        r.status=x.status;r.note=x.note.strip();admin_event(db,u,id,"suggestion-"+x.status,r.note);notify(db,r.author_id,"Place suggestion","Your suggestion was "+r.status,"/live/#suggest");db.commit()
        return {"ok":True}
    @app.post(P+"/inquiries",status_code=201)
    def inquiry_create(x:InquiryInput,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        throttle(db,"inquiries:"+u.id,20,3600)
        r=db.get(Record,x.record_id)
        if not r or r.kind not in {"businesses","creators"} or r.published is None or not r.owner_id or not active(db,r.owner_id): fail(404,"Listing does not accept inquiries")
        if u.id==r.owner_id: fail(422,"Cannot contact your own listing")
        msg=clean(x.message,1500)
        if len(msg)<3: fail(422,"Enter a message")
        item=Inquiry(id=uid(),sender_id=u.id,recipient_id=r.owner_id,record_id=r.id,message=msg,reply="",status="open",created=now())
        db.add(item);notify(db,r.owner_id,"New inquiry","A traveler sent a message about "+r.published["title"],"/live/#inquiries");db.commit();return {"id":item.id,"status":item.status}
    @app.get(P+"/inquiries")
    def inquiries(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        rows=db.scalars(select(Inquiry).where((Inquiry.sender_id==u.id)|(Inquiry.recipient_id==u.id)).order_by(Inquiry.created.desc()).limit(200))
        return [{"id":r.id,"record_id":r.record_id,"title":db.get(Record,r.record_id).draft.get("title","Listing"),"message":r.message,"reply":r.reply,"status":r.status,"incoming":r.recipient_id==u.id,"created":r.created} for r in rows]
    @app.put(P+"/inquiries/{id}")
    def reply(id:str,x:ReplyInput,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        r=db.scalar(select(Inquiry).where(Inquiry.id==id).with_for_update())
        if not r or r.recipient_id!=u.id: fail(404,"Inquiry not found")
        if r.status=="closed": fail(409,"Inquiry closed")
        r.reply=clean(x.reply,1500);r.status="closed" if x.close else "answered";notify(db,r.sender_id,"Inquiry response","Your inquiry was updated.","/live/#inquiries");db.commit()
        return {"ok":True}
    @app.post(P+"/reviews",status_code=201)
    def add_review(x:ReviewInput,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        throttle(db,"review:"+u.id,10,3600)
        # Lock author to serialize one review per destination across workers.
        db.scalar(select(Account).where(Account.id==u.id).with_for_update())
        r=db.get(Record,x.destination_id)
        if not r or r.kind!="destinations" or r.published is None: fail(404,"Destination not found")
        if db.scalar(select(Review).where(Review.author_id==u.id,Review.destination_id==r.id)): fail(409,"You already submitted a review for this destination")
        body=clean(x.body,1200)
        if len(body)<3: fail(422,"Enter a review")
        row=Review(id=uid(),author_id=u.id,destination_id=r.id,rating=x.rating,body=body,status="review",created=now())
        db.add(row);db.commit();return {"id":row.id,"status":"review"}
    @app.get(P+"/reviews/{id}")
    def public_reviews(id:str,db:Session=Depends(db_dep)):
        r=db.get(Record,id)
        if not r or r.kind!="destinations" or r.published is None: fail(404,"Destination not found")
        return [{"id":x.id,"rating":x.rating,"body":x.body,"author":db.get(Account,x.author_id).name,"created":x.created} for x in db.scalars(select(Review).where(Review.destination_id==id,Review.status=="approved").order_by(Review.created.desc()).limit(100)) if active(db,x.author_id)]
    @app.get(P+"/admin/reviews")
    def review_queue(u:Account=Depends(admin),db:Session=Depends(db_dep)):
        return [{"id":x.id,"destination_id":x.destination_id,"rating":x.rating,"body":x.body,"status":x.status,"created":x.created} for x in db.scalars(select(Review).order_by(Review.created.desc()).limit(200))]
    @app.put(P+"/admin/reviews/{id}")
    def moderate_review(id:str,x:ReviewDecision,u:Account=Depends(admin),db:Session=Depends(db_dep)):
        r=db.get(Review,id)
        if not r: fail(404,"Review not found")
        if not x.approved and not x.note.strip(): fail(422,"Reason required")
        r.status="approved" if x.approved else "rejected";admin_event(db,u,id,"review-"+r.status,x.note);notify(db,r.author_id,"Traveler review","Your review was "+r.status,"/live/#reviews/"+r.destination_id);db.commit();return {"ok":True}
    def published_destinations(db):
        return [public(r,db) for r in db.scalars(select(Record).where(Record.kind=="destinations",Record.published.is_not(None)).order_by(Record.id))]
    def destination_publication_dates(db, destination_id=None):
        # Publication audits only; draft edits must not create fresh dates.
        target=func.coalesce(Record.published_destination_id,Record.id)
        q=select(target,func.max(Audit.at)).join(Record,Audit.record_id==Record.id).where(
            Audit.action=="publish",Audit.version==Record.version,Record.published.is_not(None),
            Record.kind!="ads",((Record.kind=="destinations")|(Record.published_destination_id.is_not(None))))
        if destination_id is not None: q=q.where(target==destination_id)
        return {key:geo.publication_date(at) for key,at in db.execute(q.group_by(target))}
    @app.api_route("/destinations/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_directory(db:Session=Depends(db_dep)):
        return seo.directory(origin,published_destinations(db),settings=settings_data(db))
    @app.api_route("/destinations/{id}/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_detail(id:str,db:Session=Depends(db_dep)):
        r=db.get(Record,id)
        if not r or r.kind!="destinations" or r.published is None: fail(404,"Destination not found")
        rows=db.scalars(select(Record).where(Record.published_destination_id==id,Record.published.is_not(None),Record.kind!="ads"))
        from .sponsorship import rank_guide_children
        return seo.destination(origin,public(r,db),rank_guide_children(db,id,[public(x,db) for x in rows],active),settings=settings_data(db),modified=destination_publication_dates(db,id).get(id,""))
    categories={"nature":"Nature","heritage":"Heritage","spiritual":"Spiritual","hidden-gems":"Hidden gems"}
    @app.api_route("/guides/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_guides(db:Session=Depends(db_dep)):
        body='<section class="g9-panel"><h1>MP travel guides</h1><p>Plan a trip through Madhya Pradesh by interest or starting city. Discover heritage sites, natural landscapes, pilgrimage destinations and lesser-known places. Each collection links to published destination information; confirm current access and travel conditions before leaving.</p><div class="g9-nearby">'+''.join(seo.link("/guides/"+k+"/",v) for k,v in categories.items())+seo.link("/guides/near-indore/","Near Indore")+seo.link("/guides/near-bhopal/","Near Bhopal")+'</div></section>'
        return seo.guide(origin,"/guides/","MP travel guides","Explore by interest.",body,settings=settings_data(db))
    @app.api_route("/guides/media-credits/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_media_credits(db:Session=Depends(db_dep)):
        rows=[]
        for r in db.scalars(select(Record).where(Record.published.is_not(None),Record.kind!="ads").order_by(Record.kind,Record.id)):
            data=dict(r.published)
            if r.published_media_id:data["image"]=P+"/media/"+r.published_media_id
            rows.append({"id":r.id,"kind":r.kind,"data":data})
        return seo.media_credits(origin,rows,festivals.published(festivals.config(db)),settings=settings_data(db))
    @app.api_route("/guides/events/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_events(db:Session=Depends(db_dep)):
        return event_pages.directory(origin,festivals.published(festivals.config(db)),settings=settings_data(db))
    @app.api_route("/guides/events/{id}/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_event(id:str,db:Session=Depends(db_dep)):
        events=festivals.published(festivals.config(db))
        e=next((x for x in events if x["id"]==id),None)
        if e is None:fail(404,"Event not found")
        return event_pages.detail(origin,e,[x for x in events if x["id"]!=id],settings=settings_data(db))
    @app.api_route("/guides/{kind}/",methods=["GET","HEAD"],response_class=HTMLResponse,include_in_schema=False)
    def seo_collection(kind:str,db:Session=Depends(db_dep)):
        rows=published_destinations(db)
        if kind in categories:
            category=categories[kind]
            return seo.directory(origin,[r for r in rows if r["data"].get("category")==category or (kind=="hidden-gems" and r["data"].get("hidden"))],category,settings=settings_data(db))
        if kind not in {"near-indore","near-bhopal"}: fail(404,"Guide not found")
        from math import radians,sin,cos,asin,sqrt
        city,lat,lon=("Indore",22.7196,75.8577) if kind=="near-indore" else ("Bhopal",23.2599,77.4126)
        def distance(r):
            data=r["data"]
            if data.get("latitude") is None or data.get("longitude") is None:return float("inf")
            try:x,y=float(data["latitude"]),float(data["longitude"])
            except (ValueError,TypeError):return float("inf")
            a=sin(radians(x-lat)/2)**2+cos(radians(lat))*cos(radians(x))*sin(radians(y-lon)/2)**2
            return 6371*2*asin(sqrt(min(1,max(0,a))))
        nearby=sorted([r for r in rows if distance(r)<=100],key=distance)
        return seo.guide(origin,"/guides/"+kind+"/","Places near "+city,"Published places within 100 km straight-line distance.",'<section class="g9-panel"><h1>Places near '+city+'</h1><p>Within 100 km straight-line distance; road distance may differ.</p></section>'+seo.cards(nearby),settings=settings_data(db))
    @app.api_route("/sitemap.xml",methods=["GET","HEAD"],include_in_schema=False)
    def sitemap(db:Session=Depends(db_dep)):
        paths=["/","/destinations/","/guides/"]+legal.paths()+["/guides/"+x+"/" for x in [*categories,"near-indore","near-bhopal"]]+["/destinations/"+r["id"]+"/" for r in published_destinations(db)]
        paths+=festivals.event_paths(db)+["/guides/media-credits/"]
        modified={"/destinations/"+key+"/":value for key,value in destination_publication_dates(db).items() if value}
        return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join("<url><loc>"+seo.e(origin+p)+"</loc>"+("<lastmod>"+seo.e(modified[p])+"</lastmod>" if p in modified else "")+"</url>" for p in paths)+"</urlset>",media_type="application/xml")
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
        require_business_phone(db,u,allow_testing=True)
        if u.role not in {"creator","business","admin"}: fail(403,"Contributor role required")
        # Editorial staff manage the entire tourism catalog, not a personal gallery.
        # No lifetime media count cap for administrators; retain a generous hourly
        # abuse guard and the same decoded-image size/format validation.
        if u.role=="admin":
            throttle(db,"media:"+u.id,600,3600)
        else:
            throttle(db,"media:"+u.id,20,3600)
            if db.scalar(select(func.count()).select_from(Media).where(Media.owner_id==u.id))>=100: fail(409,"Media quota reached")
        if not accepts_content_type(request.headers.get("content-type","")): fail(415,"Use "+FORMAT_LABEL)
        data=bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data)>IMAGE_LIMIT: fail(413,"Image exceeds 3 MB")
        try:
            with Image.open(io.BytesIO(data),formats=UPLOAD_IMAGE_FORMATS) as im:
                if im.format not in UPLOAD_IMAGE_FORMATS or im.width*im.height>12_000_000: fail(422,"Invalid image")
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
            visible=db.scalar(select(Record.id).where(Record.kind=="businesses",Record.published.is_not(None),
                or_(*[Record.published["mediaIds"][i].as_string()==id for i in range(BUSINESS_PHOTO_LIMIT)])).limit(1))
        if not visible:
            visible=id in festivals.media_ids(db,public_only=True)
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
        return {"pending_entries":db.scalar(select(func.count()).select_from(Suggestion).where(Suggestion.status=="review")),"pending_reviews":db.scalar(select(func.count()).select_from(Review).where(Review.status=="review")),"suspended_accounts":db.scalar(select(func.count()).select_from(AccountState).where(AccountState.suspended.is_(True))),"accounts":db.scalar(select(func.count()).select_from(Account).where(Account.role.in_(ROLES))),
                "referred_registrations":db.scalar(select(func.count()).select_from(Account).where(Account.referred_by.is_not(None))),
                "published_records":db.scalar(select(func.count()).select_from(Record).where(Record.published.is_not(None))),
                "published_destinations":db.scalar(select(func.count()).select_from(Record).where(Record.kind=="destinations",Record.published.is_not(None))),
                "published_attractions":db.scalar(select(func.count()).select_from(Record).where(Record.kind=="attractions",Record.published.is_not(None))),
                "pageviews":pageviews.summary(db,now()),
                "events":[{"key":m.key,"count":m.count} for m in db.scalars(select(Metric).where(~Metric.key.like(pageviews.PREFIX+"%")).order_by(Metric.key.desc()).limit(200))]}
    @app.get(P+"/notifications")
    def notifications(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        return {"unread":db.scalar(select(func.count()).select_from(Notice).where(Notice.account_id==u.id,Notice.read.is_(False))),"items":[{"id":r.id,"title":r.title,"body":r.body,"path":r.path,"read":r.read,"created":r.created} for r in db.scalars(select(Notice).where(Notice.account_id==u.id).order_by(Notice.created.desc(),Notice.id).limit(100))]}
    @app.post(P+"/notifications/read")
    def read_notices(u:Account=Depends(actor),db:Session=Depends(db_dep)):
        db.execute(update(Notice).where(Notice.account_id==u.id).values(read=True));db.commit();return {"ok":True}
    @app.post(P+"/auth/delete-account")
    def delete_account(x:DeleteAccountInput,response:Response,u:Account=Depends(actor),db:Session=Depends(db_dep)):
        if u.role=="admin": fail(403,"Administrator deletion requires server operator")
        if x.confirmation!="DELETE": fail(422,"Type DELETE to confirm")
        throttle(db,"delete:"+u.id,5,3600)
        db.execute(update(Account).where(Account.id==u.id).values(created=Account.created))
        try: valid=PH.verify(u.password,x.password)
        except VerificationError: valid=False
        if not valid: fail(401,"Incorrect password")
        if db.scalar(select(Order.id).where(((Order.buyer_id==u.id)|(Order.seller_id==u.id)),Order.status.not_in({"cancelled","completed","refunded","expired","paid"})).limit(1)): fail(409,"Resolve open bookings, invoices or refunds before account deletion")
        if db.scalar(select(Order.id).where(((Order.buyer_id==u.id)|(Order.seller_id==u.id)),Order.kind=="booking",Order.status=="paid").limit(1)): fail(409,"Complete or refund paid bookings before account deletion")
        for r in db.scalars(select(Record).where(Record.owner_id==u.id).with_for_update()):
            r.published=None;r.published_media_id=None;r.published_destination_id=None;r.draft={"title":"Deleted account listing"};r.status="archived";r.review_note="Account deleted";r.version+=1;r.updated=now()
        db.execute(delete(SuggestionDetails).where(SuggestionDetails.suggestion_id.in_(select(Suggestion.id).where(Suggestion.author_id==u.id))))
        for model,col in [(LoginSession,LoginSession.account_id),(MailToken,MailToken.account_id),(VerifiedPhone,VerifiedPhone.account_id),(BusinessLoginPhone,BusinessLoginPhone.account_id),(Journey,Journey.account_id),(CreatorFollow,CreatorFollow.account_id),(Review,Review.author_id),(Suggestion,Suggestion.author_id),(Notice,Notice.account_id)]:
            db.execute(delete(model).where(col==u.id))
        db.execute(delete(Inquiry).where((Inquiry.sender_id==u.id)|(Inquiry.recipient_id==u.id)))
        # Keep only shared media still referenced by another published/draft record.
        used=set()
        for r in db.scalars(select(Record).where((Record.owner_id!=u.id)|(Record.owner_id.is_(None)))):
            for d in (r.draft,r.published or {}):
                used.update(record_media_ids(d))
        used.update(festivals.media_ids(db))
        for m in db.scalars(select(Media).where(Media.owner_id==u.id)):
            if m.id not in used: db.delete(m)
        db.execute(update(Account).where(Account.referred_by==u.id).values(referred_by=None))
        u.name="Deleted account";u.email=u.id+"@deleted.invalid";u.password=PH.hash(secrets.token_urlsafe(48));u.invite_code=secrets.token_hex(12);u.referred_by=None
        st=account_state(db,u.id);st.suspended=True;st.email_verified=False;st.reason="Account deleted"
        db.add(DeletedAccount(account_id=u.id,created=now()))
        db.execute(update(Notice).where(Notice.account_id==u.id).values(read=True))
        db.commit();response.delete_cookie(COOKIE,path="/");return {"ok":True,"retained":"Pseudonymized transaction and audit records; external provider data and backups follow their retention policies"}
    from .entries import install as install_entries
    install_entries(app,P,db_dep,actor,admin,throttle,ip,admin_event,start_session,safe_user,token_mail)
    from .commerce import install
    install(app,P,db_dep,actor,admin,throttle,active,require_business_phone,origin,admin_event)
    from .sponsorship import install as install_sponsorship
    install_sponsorship(app,P,db_dep,actor,admin,throttle,active,admin_event,ip,secret)
    from .payment_settings import install as install_payment_settings
    install_payment_settings(app,P,db_dep,admin,throttle,admin_event,password_valid)
    from .adsterra import install as install_adsterra
    install_adsterra(app,P,db_dep,admin,throttle,admin_event,password_valid)
    festivals.install(app,P,db_dep,admin,throttle,admin_event)
    pageviews.install(app,P,db_dep,origin,throttle,ip)
    return app

app = create_app()
