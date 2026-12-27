"""Public ad snippets are isolated in opaque-origin browser frames."""
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

SLOTS=("native","mobile","rectangle","desktop")
KEY="adsterra_config"
class Config(BaseModel):
    enabled: bool=False
    home: bool=False
    destination: bool=False
    articles: bool=False
    codes: dict[str,str]=Field(default_factory=dict)
    password: str=Field(default="",max_length=128)

def install(app,P,db_dep,admin,throttle,admin_event,password_valid):
    from .api import SiteSetting
    def read(db):
        row=db.get(SiteSetting,KEY)
        return row.value if row else {"enabled":False,"home":False,"destination":False,"articles":False,"codes":{}}
    @app.get(P+"/admin/adsterra")
    def get(u=Depends(admin),db=Depends(db_dep)):
        return read(db)
    @app.put(P+"/admin/adsterra")
    def save(x:Config,u=Depends(admin),db=Depends(db_dep)):
        throttle(db,"adsterra:"+u.id,20,3600)
        if not password_valid(u,x.password):raise HTTPException(401,"Incorrect administrator password")
        if set(x.codes)-set(SLOTS) or any(len(v)>12000 for v in x.codes.values()):raise HTTPException(422,"Invalid ad snippets")
        data={"enabled":x.enabled,"home":x.home,"destination":x.destination,"articles":x.articles,"codes":{k:x.codes.get(k,"").strip() for k in SLOTS}}
        row=db.get(SiteSetting,KEY)
        if row:row.value=data
        else:db.add(SiteSetting(key=KEY,value=data))
        admin_event(db,u,"site","adsterra-settings")
        db.commit()
        return data
    @app.get(P+"/adsterra")
    def public_config(db=Depends(db_dep)):
        data=read(db)
        return data if data.get("enabled") else {"enabled":False}
