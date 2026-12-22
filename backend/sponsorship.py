"""Paid, destination-scoped business sponsorships; no trial or audience tracking."""
import hashlib
import hmac
import re
import secrets
from fastapi import Depends, Request
from pydantic import Field
from sqlalchemy import select, update, func
from . import cashfree

DURATIONS={"15d":15,"30d":30,"180d":180}
DEFAULTS={"prices":{"15d":9900,"30d":17900,"180d":79900},"capacity":6,"overrides":{},"support_phone":""}
DAY=86400

def eligible(db,r,destination,active):
    from .api import Record, Account, DeletedAccount
    if not r or r.kind!="businesses" or not r.published or not r.owner_id or r.published.get("destinationId")!=destination: return False
    d=db.get(Record,destination);u=db.get(Account,r.owner_id)
    return bool(d and d.kind=="destinations" and d.published and u and u.role=="business" and not db.get(DeletedAccount,u.id) and active(db,u.id))

def active_campaigns(db,destination,active):
    from .api import LocalSponsorship as S, Order, Record, now
    t=now();out={}
    rows=db.execute(select(S,Order).join(Order,Order.id==S.order_id).where(S.destination_id==destination,S.starts>0,S.starts<=t,S.ends>t,S.suspended.is_(False),S.released.is_(False),Order.status=="paid").order_by(S.starts,S.order_id)).all()
    for c,o in rows:
        r=db.get(Record,c.record_id)
        if c.record_id not in out and eligible(db,r,destination,active) and r.owner_id==o.buyer_id:out[c.record_id]=c
    return out

def rank_guide_children(db,destination,children,active):
    """Same sparse placement for server-rendered destination guides; no visitor identity."""
    from random import SystemRandom
    businesses=[r for r in children if r["kind"]=="businesses"]
    eligible_ids=active_campaigns(db,destination,active)
    candidates=[r for r in businesses if r["id"] in eligible_ids]
    SystemRandom().shuffle(candidates)
    positions=[i for i in (0,3,7) if i<len(businesses)][:len(candidates)]
    chosen=candidates[:len(positions)];ids={r["id"] for r in chosen}
    regular=iter(r for r in businesses if r["id"] not in ids);paid=iter(chosen)
    ranked=[{**next(paid),"sponsored":True} if i in positions else next(regular) for i in range(len(businesses))]
    return [r for r in children if r["kind"]!="businesses"]+ranked

def sync_campaign(db,order,state,active):
    """Called inside the same locked order transaction as verified payment transitions."""
    from .api import LocalSponsorship, Record, now, notify
    if order.kind!="local_ad": return
    c=db.scalar(select(LocalSponsorship).where(LocalSponsorship.order_id==order.id).with_for_update())
    if not c: return
    if state in {"expired","cancelled","refunded"}:
        c.released=True
    elif state=="paid" and not c.starts:
        r=db.get(Record,c.record_id)
        if not eligible(db,r,c.destination_id,active) or r.owner_id!=order.buyer_id:
            order.status="refund_required"
            notify(db,order.buyer_id,"Sponsorship needs attention","Payment received but the original listing is unavailable. Contact support for resolution.","/live/#promote/"+c.record_id)
            return
        # A renewal begins after the last paid period, not at the time of purchase.
        last=db.scalar(select(func.max(LocalSponsorship.ends)).where(LocalSponsorship.record_id==c.record_id,
            LocalSponsorship.destination_id==c.destination_id,LocalSponsorship.released.is_(False),
            LocalSponsorship.order_id!=order.id)) or 0
        c.starts=max(now(),last);c.ends=c.starts+c.days*DAY
        notify(db,order.buyer_id,"Sponsorship confirmed","Your paid local promotion is ready or scheduled.","/live/#promote/"+c.record_id)

def install(app,P,db_dep,actor,admin,throttle,active,admin_event,ip,secret):
    from .api import LocalSponsorship as S, Order, Record, Account, SiteSetting, Input, uid, now, fail, normalize_public_mobile
    class Settings(Input):
        prices:dict[str,int]
        capacity:int=Field(ge=1,le=30)
        overrides:dict[str,int]=Field(default_factory=dict,max_length=500)
        support_phone:str=Field(default="",max_length=30)
    class Purchase(Input):
        record_id:str=Field(min_length=1,max_length=80)
        package:str=Field(max_length=12)
        expected_amount:int=Field(ge=100,le=10_000_000)
        request_id:str=Field(min_length=16,max_length=80)
    class Manual(Purchase):
        method:str=Field(max_length=12)
        reference:str=Field(min_length=3,max_length=70)
        received:bool
    class Decision(Input):
        action:str=Field(max_length=20)
        note:str=Field(min_length=3,max_length=300)
    class Event(Input):
        ticket:str=Field(max_length=200)
        event:str=Field(max_length=20)
    def config(db):
        st=db.get(SiteSetting,"local_sponsorship")
        return {**DEFAULTS,**(st.value if st else {})}
    def limit_for(cfg,d):return cfg["overrides"].get(d,cfg["capacity"])
    def held(c,t): return not c.released and (not c.starts or c.ends>t)
    def campaign_state(db,c,o,r):
        if o.status!="paid": return o.status
        if c.ends<=now(): return "expired"
        if c.suspended:return "suspended"
        if not eligible(db,r,c.destination_id,active) or r.owner_id!=o.buyer_id:return "unavailable"
        return "scheduled" if c.starts>now() else "active"
    def serialize(db,c,o,r,administrator=False):
        d=db.get(Record,c.destination_id)
        result={"id":c.order_id,"record_id":c.record_id,"business":(r.published or r.draft).get("title","Business") if r else "Business",
            "destination_id":c.destination_id,"destination":d.published.get("title",d.id) if d and d.published else c.destination_id,
            "days":c.days,"amount":o.amount,"method":o.method,"provider":"Cashfree" if cashfree.handles(o) else "Razorpay" if o.method=="online" else "manual","status":campaign_state(db,c,o,r),"payment_status":o.status,
            "starts":c.starts,"ends":c.ends,"created":o.created,"payment_url":o.payment_url if not administrator and o.status=="payment_pending" else "",
            "impressions":c.impressions,"profile_clicks":c.profile_clicks,"call_clicks":c.call_clicks,"whatsapp_clicks":c.whatsapp_clicks}
        if administrator:result.update(reference=o.payment_id,note=c.note,owner_id=o.buyer_id,suspended=c.suspended)
        return result
    def buy(db,u,x,manual=False):
        if x.package not in DURATIONS:fail(422,"Choose a valid package")
        throttle(db,"local-sponsor-purchase:"+u.id,30,3600)
        r=db.get(Record,x.record_id)
        dest=r.published.get("destinationId","") if r and r.published else ""
        if not eligible(db,r,dest,active):fail(422,"Choose a live business linked to a published destination")
        if not manual and (u.role!="business" or r.owner_id!=u.id):fail(403,"Only the business owner can promote this listing")
        # Serialize capacity allocation for a destination on SQLite and MySQL.
        db.execute(update(Record).where(Record.id==dest).values(version=Record.version))
        r=db.scalar(select(Record).where(Record.id==x.record_id).with_for_update().execution_options(populate_existing=True))
        if not eligible(db,r,dest,active) or (not manual and r.owner_id!=u.id):fail(409,"Business location or status changed; reload")
        cfg=config(db);amount=cfg["prices"][x.package];t=now()
        # Current locking read: includes unpaid reservations and queued renewals.
        campaigns=list(db.scalars(select(S).where(S.destination_id==dest).with_for_update().execution_options(populate_existing=True)))
        existing=next((c for c in campaigns if c.record_id==r.id and c.request_id==x.request_id),None)
        if existing:
            o=db.get(Order,existing.order_id)
            if existing.days!=DURATIONS[x.package] or o.amount!=x.expected_amount or (o.method=="online")==manual:fail(409,"Purchase reference already used")
            return serialize(db,existing,o,r,manual)
        if x.expected_amount!=amount:fail(409,"Package price changed; refresh the page")
        current=[c for c in campaigns if held(c,t)]
        if any(c.record_id==r.id and not c.starts for c in current):fail(409,"Resolve the pending payment for this business before purchasing again")
        if r.id not in {c.record_id for c in current} and len({c.record_id for c in current})>=limit_for(cfg,dest):fail(409,"All local sponsorship slots are booked. Contact support or try later.")
        if manual:
            if not x.received or x.method not in {"cash","upi","bank"} or len(x.reference.strip())<3:fail(422,"Confirm payment received and enter a payment/receipt reference")
            reference=x.reference.strip()
            # A receipt can fund only one package. Cash receipts also need a unique reference.
            if db.scalar(select(S.order_id).where(S.manual_reference==reference.casefold())):fail(409,"Manual receipt reference already recorded")
        else:
            if not cashfree.credentials(db=db):fail(503,"Cashfree payments are not configured. Contact sponsorship support.")
            # Existing email-only businesses can link their private mobile before paying.
            from .api import BusinessLoginPhone, VerifiedPhone
            if not db.get(BusinessLoginPhone,r.owner_id) and not db.get(VerifiedPhone,r.owner_id):fail(422,"Link your mobile in Account settings before online payment, or contact support")
            reference=""
        o=Order(id=uid(),kind="local_ad",buyer_id=r.owner_id,seller_id=None,record_id=r.id,offer_id="" if manual else cashfree.marker(db),title=(r.published["title"]+" — "+str(DURATIONS[x.package])+" days local sponsorship")[:500],
            start="",end="",quantity=1,guests=0,amount=amount,method=x.method if manual else "online",status="paid" if manual else "payment_pending",request_id=x.request_id,
            attempted=False,provider_id="",payment_id=reference,payment_url="",expires=t+1800,created=t,updated=t)
        db.add(o);db.flush()
        c=S(order_id=o.id,record_id=r.id,destination_id=dest,request_id=x.request_id,days=DURATIONS[x.package],starts=0,ends=0,suspended=False,released=False,
            manual_reference=reference.casefold() if manual else None,note="",impressions=0,profile_clicks=0,call_clicks=0,whatsapp_clicks=0)
        from sqlalchemy.exc import IntegrityError
        try:
            db.add(c);db.flush()
            if manual:
                sync_campaign(db,o,"paid",active)
                admin_event(db,u,r.id,"local-sponsor-manual",o.id+" · "+str(amount)+" paise · "+x.method+" · "+reference)
            db.commit()
        except IntegrityError:db.rollback();fail(409,"Duplicate purchase or receipt; reload")
        return serialize(db,c,o,r,manual)
    @app.get(P+"/sponsorships")
    def mine(record_id:str="",u=Depends(actor),db=Depends(db_dep)):
        if u.role!="business":fail(403,"Business account required")
        cfg=config(db)
        businesses=list(db.scalars(select(Record).where(Record.kind=="businesses",Record.owner_id==u.id)))
        choices=[]
        for r in businesses:
            dest=r.published.get("destinationId","") if r.published else ""
            if not eligible(db,r,dest,active):continue
            d=db.get(Record,dest)
            count=len({c.record_id for c in db.scalars(select(S).where(S.destination_id==dest)) if held(c,now())})
            own=any(c.record_id==r.id and held(c,now()) for c in db.scalars(select(S).where(S.destination_id==dest,S.record_id==r.id)))
            choices.append({"id":r.id,"name":r.published["title"],"destination_id":dest,"destination":d.published["title"],"available":own or count<limit_for(cfg,dest)})
        q=select(S,Order).join(Order,Order.id==S.order_id).where(Order.buyer_id==u.id)
        if record_id:q=q.where(S.record_id==record_id)
        rows=db.execute(q.order_by(Order.created.desc(),Order.id).limit(200)).all()
        return {"packages":[{"id":k,"days":v,"amount":cfg["prices"][k]} for k,v in DURATIONS.items()],"support_phone":cfg["support_phone"] or ((site.value if (site:=db.get(SiteSetting,"site")) else {}).get("contact_phone","")),"online":bool(cashfree.credentials(db=db)),"provider":"Cashfree","businesses":choices,"campaigns":[serialize(db,c,o,db.get(Record,c.record_id)) for c,o in rows]}
    @app.post(P+"/sponsorships",status_code=201)
    def purchase(x:Purchase,u=Depends(actor),db=Depends(db_dep)):return buy(db,u,x)
    @app.get(P+"/admin/sponsorships")
    def list_admin(u=Depends(admin),db=Depends(db_dep)):
        cfg=config(db);choices=[]
        for r in db.scalars(select(Record).where(Record.kind=="businesses",Record.published.is_not(None)).order_by(Record.id).limit(5000)):
            dest=r.published.get("destinationId","")
            if eligible(db,r,dest,active):
                d=db.get(Record,dest);choices.append({"id":r.id,"name":r.published["title"],"destination":d.published["title"],"destination_id":dest})
        rows=db.execute(select(S,Order).join(Order,Order.id==S.order_id).order_by(Order.created.desc(),Order.id).limit(500)).all()
        summary={}
        t=now()
        for c,o in db.execute(select(S,Order).join(Order,Order.id==S.order_id).where(S.released.is_(False),((S.starts==0)|(S.ends>t)))):
            d=db.get(Record,c.destination_id)
            group=summary.setdefault(c.destination_id,{"id":c.destination_id,"destination":d.published["title"] if d and d.published else c.destination_id,"held":set(),"active":set(),"capacity":limit_for(cfg,c.destination_id)})
            group["held"].add(c.record_id)
            if campaign_state(db,c,o,db.get(Record,c.record_id))=="active":group["active"].add(c.record_id)
        counts=[{**g,"held":len(g["held"]),"active":len(g["active"])} for g in summary.values()]
        return {"settings":cfg,"payment_provider":"Cashfree","payment_configured":bool(cashfree.credentials(db=db)),"payment_mode":cashfree.mode(db),"businesses":choices,"destination_summary":sorted(counts,key=lambda x:x["destination"]),"campaigns":[serialize(db,c,o,db.get(Record,c.record_id),True) for c,o in rows],
            "gross_paid":db.scalar(select(func.coalesce(func.sum(Order.amount),0)).where(Order.kind=="local_ad",Order.status=="paid")) or 0}
    @app.put(P+"/admin/sponsorship-settings")
    def save_settings(x:Settings,u=Depends(admin),db=Depends(db_dep)):
        if set(x.prices)!=set(DURATIONS) or any(type(v)!=int or not 100<=v<=10_000_000 for v in x.prices.values()):fail(422,"Enter a positive price for every package")
        for dest,cap in x.overrides.items():
            r=db.get(Record,dest)
            if not r or r.kind!="destinations" or not r.published or not 1<=cap<=30:fail(422,"Invalid destination capacity")
        values=x.model_dump();values["support_phone"]=normalize_public_mobile(x.support_phone)
        st=db.get(SiteSetting,"local_sponsorship")
        if st:st.value=values
        else:db.add(SiteSetting(key="local_sponsorship",value=values))
        admin_event(db,u,"local-sponsorship","sponsor-settings");db.commit();return values
    @app.post(P+"/admin/sponsorships",status_code=201)
    def manual(x:Manual,u=Depends(admin),db=Depends(db_dep)):return buy(db,u,x,True)
    @app.put(P+"/admin/sponsorships/{id}")
    def decide(id:str,x:Decision,u=Depends(admin),db=Depends(db_dep)):
        # Same lock order as payment reconciliation: order before sponsorship.
        o=db.scalar(select(Order).where(Order.id==id,Order.kind=="local_ad").with_for_update())
        c=db.scalar(select(S).where(S.order_id==id).with_for_update())
        if not c or not o:fail(404,"Sponsorship not found")
        if x.action not in {"suspend","resume"} or not x.note.strip():fail(422,"Choose an action and enter a reason")
        if o.status!="paid" or c.ends<=now():fail(409,"Only current or scheduled paid campaigns can be changed")
        if x.action=="resume" and not eligible(db,db.get(Record,c.record_id),c.destination_id,active):fail(409,"Original listing is unavailable")
        c.suspended=x.action=="suspend";c.note=x.note.strip()
        admin_event(db,u,c.record_id,"sponsor-"+x.action,c.order_id+" · "+c.note);db.commit()
        return serialize(db,c,o,db.get(Record,c.record_id),True)
    def ticket(cid):
        value=cid+"."+str(now()+1800)+"."+secrets.token_hex(8)
        return value+"."+hmac.new(secret.encode(),value.encode(),hashlib.sha256).hexdigest()
    @app.get(P+"/public-sponsorships/{destination_id}")
    def public_sponsors(destination_id:str,db=Depends(db_dep)):
        return [{"business_id":rid,"ticket":ticket(c.order_id)} for rid,c in active_campaigns(db,destination_id,active).items()]
    @app.post(P+"/sponsorship-events",status_code=202)
    def event(x:Event,request:Request,db=Depends(db_dep)):
        fields={"impression":"impressions","profile":"profile_clicks","call":"call_clicks","whatsapp":"whatsapp_clicks"}
        parts=x.ticket.split(".")
        if x.event not in fields or len(parts)!=4 or not re.fullmatch(r"[a-f0-9]{32}",parts[0]) or not parts[1].isdigit():fail(422,"Invalid event")
        value=".".join(parts[:3])
        if int(parts[1])<now() or not hmac.compare_digest(parts[3],hmac.new(secret.encode(),value.encode(),hashlib.sha256).hexdigest()):fail(422,"Expired or invalid placement")
        throttle(db,"sponsor-event-ip:"+ip(request),240,3600)
        # At most one event of each kind per short-lived placement ticket.
        throttle(db,"sponsor-event:"+x.ticket+":"+x.event,1,3600)
        c=db.get(S,parts[0]);o=db.get(Order,parts[0]);r=db.get(Record,c.record_id) if c else None
        if not c or not o or c.suspended or c.released or not c.starts<=now()<c.ends or o.status!="paid" or not eligible(db,r,c.destination_id,active):return {"ok":False}
        field=fields[x.event];db.execute(update(S).where(S.order_id==c.order_id).values({field:getattr(S,field)+1}));db.commit()
        return {"ok":True}
