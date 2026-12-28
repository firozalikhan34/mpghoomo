"""Privacy-conscious first-party aggregate pageviews, not unique visitors.

Use existing metrics and expiring rate-bucket tables. One random, per-view
receipt prevents retry duplication; no visitor identifier or URL is retained.
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

PREFIX="pageview:"
IST=ZoneInfo("Asia/Kolkata")
BOT=re.compile(r"bot\b|crawler|spider|slurp|headless|preview|facebookexternalhit|telegrambot|discordbot|curl/|wget/|python-requests|python-httpx|httpx/|scrapy|lighthouse|uptimerobot|pingdom",re.I)
class PageView(BaseModel):
    model_config=ConfigDict(extra="forbid")
    view_id:str=Field(pattern=r"^[a-f0-9]{32}$")
    surface:Literal["explorer","public_workspace","guide"]

def day_at(timestamp):
    return datetime.fromtimestamp(timestamp,IST).date().isoformat()

def summary(db,timestamp):
    from .api import Metric
    today=day_at(timestamp)
    total,first=db.execute(select(func.coalesce(func.sum(Metric.count),0),func.min(Metric.key)).where(Metric.key.like(PREFIX+"%"))).one()
    row=db.get(Metric,PREFIX+today)
    return {"today":row.count if row else 0,"total":int(total),"day":today,"since":first[len(PREFIX):] if first else None,"timezone":"Asia/Kolkata"}

def install(app,P,db_dep,origin,throttle,ip):
    from fastapi import Depends,Request,HTTPException
    from .api import Account,LoginSession,RateBucket,Metric,COOKIE,digest
    from . import api
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from sqlalchemy.dialects.mysql import insert as mysql_insert
    @app.post(P+"/pageviews",status_code=202)
    def pageview(x:PageView,request:Request,db=Depends(db_dep)):
        headers=request.headers
        if headers.get("origin")!=origin or headers.get("sec-fetch-site") not in {None,"same-origin"}:
            raise HTTPException(403,"Same-origin page views only")
        ua=headers.get("user-agent","")
        if not ua or BOT.search(ua) or headers.get("sec-gpc")=="1" or headers.get("dnt")=="1":
            return {"counted":False}
        if any(word in (headers.get("purpose","")+" "+headers.get("sec-purpose","")).lower() for word in ("prefetch","prerender")):
            return {"counted":False}
        t=api.now()
        token=request.cookies.get(COOKIE,"")
        session=db.get(LoginSession,digest(token)) if 32<=len(token)<=128 else None
        if session and session.expires>t:
            account=db.get(Account,session.account_id)
            if account and account.role=="admin":return {"counted":False}
        receipt=digest("pageview-receipt:"+x.view_id)
        if db.get(RateBucket,receipt):return {"counted":False}
        # Generous shared-IP abuse guard. IP is hashed by the existing limiter.
        throttle(db,"public-pageview:"+ip(request),600,60)
        key=PREFIX+day_at(t)
        try:
            db.add(RateBucket(key=receipt,count=1,expires=t+172800))
            db.flush()
        except IntegrityError:
            db.rollback();return {"counted":False}
        # Same transaction as receipt: retries cannot double-count and concurrent
        # requests cannot overwrite a daily counter.
        if db.get_bind().dialect.name=="mysql":
            stmt=mysql_insert(Metric).values(key=key,count=1).on_duplicate_key_update(count=Metric.count+1)
        else:
            stmt=sqlite_insert(Metric).values(key=key,count=1).on_conflict_do_update(index_elements=[Metric.key],set_={"count":Metric.count+1})
        db.execute(stmt);db.commit()
        return {"counted":True}
