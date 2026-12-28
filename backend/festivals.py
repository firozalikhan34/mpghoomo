"""Admin-managed homepage events. Defaults are official MP Tourism schedule entries."""
from datetime import date, datetime
from zoneinfo import ZoneInfo
from copy import deepcopy
from urllib.parse import urlsplit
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

class Festival(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    id:str=Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    title:str=Field(min_length=1,max_length=160)
    location:str=Field(min_length=1,max_length=200)
    start_date:date
    end_date:date
    description:str=Field(min_length=1,max_length=1200)
    source_url:str=Field(min_length=8,max_length=800)
    enabled:bool=True
    @field_validator("source_url")
    @classmethod
    def secure_source(cls,v):
        try:p=urlsplit(v)
        except ValueError:raise ValueError("Enter a valid HTTPS source")
        if p.scheme!="https" or not p.hostname or p.username or p.password or any(c.isspace() or c in '<>"\'' for c in v):
            raise ValueError("Enter a valid HTTPS source")
        return v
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
    return deepcopy(row.value if row else DEFAULTS)

def visible(cfg,day=None):
    day=str(day or datetime.now(ZoneInfo("Asia/Kolkata")).date())
    if not cfg["enabled"]:return []
    return [{**e,"status":"ongoing" if e["start_date"]<=day else "upcoming"}
            for e in sorted(cfg["events"],key=lambda e:(e["start_date"],e["id"]))
            if e["enabled"] and e["end_date"]>=day]

def public_events(db):return visible(config(db))

def install(app,P,db_dep,admin,throttle,admin_event):
    from .api import SiteSetting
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
        if row:row.value=data
        else:db.add(SiteSetting(key=KEY,value=data))
        admin_event(db,u,KEY,"update_events",str(len(data["events"]))+" events; section "+("enabled" if data["enabled"] else "disabled"))
        try:db.commit()
        except IntegrityError:
            db.rollback();raise HTTPException(409,"Events changed. Reload and try again.")
        return data
