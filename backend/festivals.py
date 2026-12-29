"""Admin-managed events, homepage highlights and indexable public event archives."""
from datetime import date, datetime
from zoneinfo import ZoneInfo
from copy import deepcopy
import re
from urllib.parse import urlsplit, quote
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

KEY="homepage_events"
DEFAULTS={"revision":0,"enabled":True,"events":[
    {"id":"mandu-festival-2026","title":"Mandu Festival 2026","location":"Mandu, Dhar","start_date":"2026-12-29","end_date":"2027-01-01",
     "description":"Four cultural evenings featuring Abhijeet Sawant, Shubham Dua, Manrajveer and a Kavi Sammelan led by Surendra Sharma. Free entry for all.",
     "source_url":"https://www.mptourism.com/mandu-festival.htm","enabled":True},
    {"id":"pachmarhi-mahotsav-2026","title":"Pachmarhi Mahotsav 2026","location":"Sandipani School Ground, Pachmarhi","start_date":"2026-12-25","end_date":"2026-12-28",
     "description":"Forest trails, carnival, local crafts and food, sporting events, live music and cultural evenings. Final day features yoga, rangoli, magic and a Sufi performance.",
     "source_url":"https://www.mptourism.com/pachmarhi-mahotsav.htm","enabled":True}
]}

# Enrich existing default records without overwriting editorial changes. The
# published schedule was verified against the MP Tourism pages on 29 Dec 2026.
DETAILS={
    "mandu-festival-2026":{
        "hindi_title":"मांडू उत्सव 2026",
        "city":"Mandu",
        "entry_info":"Free entry; open to the public.",
        "admission":"free",
        "details":"Plan a New Year visit to the historic hill town of Mandu in Dhar district. The four-day festival combines popular music, devotional songs, folk arts and Hindi poetry. Spend daylight hours exploring Mandu's heritage sites, then enjoy the cultural programme. The official announcement does not specify the exact stage address or performance start times; confirm those details before travelling.",
        "schedule":"29 December 2026 — Bollywood concert: Abhijeet Sawant and his band.\n30 December 2026 — Devotional music with Shubham Dua, plus folk performances.\n31 December 2026 — Sufi and Hindi film music by Manrajveer and band.\n1 January 2027 — Hindi poetry and humour with Surendra Sharma and fellow poets.",
        "visit_tips":"Allow extra travel time during the New Year holiday. Carry warm clothing for the evening and check local parking and access arrangements."
    },
    "pachmarhi-mahotsav-2026":{
        "hindi_title":"पचमढ़ी महोत्सव 2026",
        "city":"Pachmarhi",
        "entry_info":"Admission and activity fees were not specified in the official programme.",
        "admission":"unknown",
        "details":"The December programme combined outdoor recreation in Pachmarhi with an evening stage programme, artisan stalls and a food carnival. This is the 2026 edition's published schedule for reference; it concluded on 28 December 2026. The next edition's dates have not been announced in this source.",
        "schedule":"25 December 2026 — Forest walk from 8 am; devotional music, dance and DJ Xenial in the evening.\n26 December 2026 — Cricket from 9 am to 2 pm; acoustic music by Vedant and singer Nikita Gandhi later.\n27 December 2026 — Marathon from 6:30 am; evening concert featuring Sukriti and Prakriti Kakar.\n28 December 2026 — Yoga at 8 am, rangoli at 9 am, magic by AD Magician and a Sufi concert by Kehraas Band.\nDaily — Evening stage programme 6 pm–10:15 pm; carnival and food stalls from 3:30 pm.",
        "visit_tips":"Pachmarhi is a hill station. For a future visit, check current forest access, transport and permitted activities independently of this past event."
    }
}

# Licensed destination context, not photos of the festival itself.
COVERS={
    "mandu-festival-2026":{
        "image_url":"https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/JahazMahal.jpg/960px-JahazMahal.jpg",
        "image_credit":"Jahaz Mahal, Mandu — Aamin (resized)",
        "image_source":"https://commons.wikimedia.org/wiki/File:JahazMahal.jpg",
        "image_license_url":"https://creativecommons.org/licenses/by-sa/4.0/",
        "image_kind":"destination"
    },
    "pachmarhi-mahotsav-2026":{
        "image_url":"https://upload.wikimedia.org/wikipedia/commons/thumb/7/75/Bee_Fall_%40Pachmarhi.jpg/960px-Bee_Fall_%40Pachmarhi.jpg",
        "image_credit":"Bee Fall, Pachmarhi — BSSKrishnaS (resized)",
        "image_source":"https://commons.wikimedia.org/wiki/File:Bee_Fall_%40Pachmarhi.jpg",
        "image_license_url":"https://creativecommons.org/licenses/by-sa/4.0/",
        "image_kind":"destination"
    }
}
LOCAL_MEDIA=re.compile(r"^/api/v1/media/([a-f0-9]{32})$")

class Festival(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    id:str=Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    title:str=Field(min_length=1,max_length=160)
    location:str=Field(min_length=1,max_length=200)
    start_date:date
    end_date:date
    description:str=Field(min_length=1,max_length=1200)
    source_url:str=Field(default="",max_length=800)
    hindi_title:str=Field(default="",max_length=160)
    city:str=Field(default="",max_length=160)
    details:str=Field(default="",max_length=6000)
    schedule:str=Field(default="",max_length=6000)
    entry_info:str=Field(default="",max_length=500)
    admission:str=Field(default="unknown",pattern=r"^(unknown|free|paid)$")
    visit_tips:str=Field(default="",max_length=2000)
    image_url:str=Field(default="",max_length=800)
    image_credit:str=Field(default="",max_length=300)
    image_kind:str=Field(default="event",pattern=r"^(event|destination)$")
    image_source:str=Field(default="",max_length=800)
    image_license_url:str=Field(default="",max_length=800)
    enabled:bool=True
    @field_validator("source_url","image_source","image_license_url")
    @classmethod
    def secure_source(cls,v):
        if not v:return ""
        try:p=urlsplit(v)
        except ValueError:raise ValueError("Enter a valid HTTPS source")
        if p.scheme!="https" or not p.hostname or p.username or p.password or any(c.isspace() or c in '<>"\'' for c in v):
            raise ValueError("Enter a valid HTTPS source")
        return v
    @field_validator("image_url")
    @classmethod
    def valid_image(cls,v):
        if LOCAL_MEDIA.fullmatch(v):return v
        return cls.secure_source(v)
    @model_validator(mode="after")
    def valid_dates(self):
        if self.end_date<self.start_date:raise ValueError("End date must not precede start date")
        return self

class Settings(BaseModel):
    model_config=ConfigDict(extra="forbid")
    revision:int=Field(ge=0)
    enabled:bool
    events:list[Festival]=Field(max_length=100)
    @model_validator(mode="after")
    def distinct_ids(self):
        if len({e.id for e in self.events})!=len(self.events):raise ValueError("Duplicate event IDs")
        return self

def config(db):
    from .api import SiteSetting
    row=db.get(SiteSetting,KEY)
    cfg=deepcopy(row.value if row else DEFAULTS)
    seeds={e["id"]:e for e in DEFAULTS["events"]}
    for e in cfg["events"]:
        seed=seeds.get(e["id"])
        # Only backfill the original festival edition, never a repurposed record.
        if seed and all(e.get(k)==seed[k] for k in ("start_date","end_date","source_url")):
            for key,value in DETAILS[e["id"]].items():e.setdefault(key,value)
            if "image_kind" not in e and not e.get("image_url"):
                e.update(COVERS[e["id"]])
        e.setdefault("image_kind","event")
        e.setdefault("image_url","")
        e.setdefault("image_credit","")
        e.setdefault("image_source","")
        e.setdefault("image_license_url","")
    return cfg

def media_ids(db,public_only=False):
    ids=set()
    for event in config(db)["events"]:
        if public_only and not event["enabled"]:continue
        match=LOCAL_MEDIA.fullmatch(event.get("image_url") or "")
        if match:ids.add(match.group(1))
    return ids

def public_path(event_id):
    return "/guides/events/"+quote(event_id,safe="")+"/"

def published(cfg,day=None):
    day=str(day or datetime.now(ZoneInfo("Asia/Kolkata")).date())
    events=[{**e,"status":"completed" if e["end_date"]<day else "ongoing" if e["start_date"]<=day else "upcoming"}
            for e in cfg["events"] if e["enabled"]]
    active=sorted((e for e in events if e["status"]!="completed"),key=lambda e:(e["start_date"],e["id"]))
    past=sorted((e for e in events if e["status"]=="completed"),key=lambda e:(e["end_date"],e["id"]),reverse=True)
    return active+past

def event_paths(db):
    return ["/guides/events/"]+[public_path(e["id"]) for e in published(config(db))]

def visible(cfg,day=None):
    day=str(day or datetime.now(ZoneInfo("Asia/Kolkata")).date())
    if not cfg["enabled"]:return []
    # The master switch is for homepage placement only, not public archives.
    return [e for e in published(cfg,day) if e["status"]!="completed"]

def public_events(db):return visible(config(db))

def install(app,P,db_dep,admin,throttle,admin_event):
    from .api import SiteSetting, Media, Account
    @app.get(P+"/admin/events")
    def get_events(u=Depends(admin),db=Depends(db_dep)):
        return config(db)
    @app.put(P+"/admin/events")
    def set_events(x:Settings,u=Depends(admin),db=Depends(db_dep)):
        throttle(db,"homepage-events:"+u.id,60,3600)
        row=db.scalar(select(SiteSetting).where(SiteSetting.key==KEY).with_for_update())
        current=row.value if row else DEFAULTS
        if x.revision!=current["revision"]:raise HTTPException(409,"Events changed. Reload and try again.")
        data=x.model_dump(mode="json");data["revision"]+=1
        for event in data["events"]:
            match=LOCAL_MEDIA.fullmatch(event["image_url"])
            if match:
                media=db.get(Media,match.group(1))
                owner=db.get(Account,media.owner_id) if media else None
                if not owner or owner.role!="admin":
                    raise HTTPException(422,"Event image unavailable. Upload an image in the event editor.")
        if row:row.value=data
        else:db.add(SiteSetting(key=KEY,value=data))
        admin_event(db,u,KEY,"update_events",str(len(data["events"]))+" events; section "+("enabled" if data["enabled"] else "disabled"))
        try:db.commit()
        except IntegrityError:
            db.rollback();raise HTTPException(409,"Events changed. Reload and try again.")
        return data
