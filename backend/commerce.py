"""Date inventory, merchant payment links, sponsored campaign invoices.
No gateway credentials or payment card data are exposed to browsers.
"""
from datetime import date,timedelta,datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
import re
from fastapi import Depends, HTTPException
from pydantic import Field
from sqlalchemy import select,update,func,or_
from . import gateway, cashfree, onboarding
from .business import DATE_BOOKING_TYPES, STAY_TYPES as STAY, TRANSPORT_TYPES as TRANSPORT

HOLD={"confirmed","payment_pending","paid","cancel_requested","refund_required","payment_review"}
TERMINAL={"cancelled","completed","refunded","expired"}
def fail(code,msg): raise HTTPException(code,msg)
def today(): return datetime.now(ZoneInfo("Asia/Kolkata")).date()
def dates(start,end):
    try: a,b=date.fromisoformat(start),date.fromisoformat(end)
    except (ValueError,TypeError): fail(422,"Choose valid dates")
    if not today()<=a<b<=today()+timedelta(days=365) or (b-a).days>30: fail(422,"Choose 1–30 days within the next year")
    return a,b,[str(a+timedelta(days=i)) for i in range((b-a).days)]

def offer(record,id):
    if not record or record.kind!="businesses" or record.published is None or not record.owner_id: fail(404,"Published business unavailable")
    d=record.published
    x=next((x for x in d.get("offers",[]) if x["id"]==id),None)
    if not x or not x.get("bookable") or not x.get("available") or not x.get("quantity") or not x.get("price"): fail(409,"This offer is not available for bookings")
    if d["category"] not in DATE_BOOKING_TYPES: fail(422,"Date bookings are for accommodation or vehicle hire")
    if x["unit"].lower() not in {"per night","per day"}: fail(422,"Bookings require a nightly or daily rate")
    return x

def price(x,days,qty):
    n=int(Decimal(x["price"])*100)*days*qty
    if not 100<=n<=10_000_000: fail(422,"Booking total outside supported INR range")
    return n

def install(app,P,db_dep,actor,admin,throttle,active,require_business_phone,origin,admin_event):
    from .api import Order,OrderDay,InventoryOverride,Record,Account,Notice,Input,uid,now,notify
    def require_verified_merchant(db,record):
        seller=db.get(Account,record.owner_id)
        if not seller: fail(404,"Business unavailable")
        require_business_phone(db,seller)
    class BookingInput(Input):
        record_id:str=Field(max_length=80)
        offer_id:str=Field(max_length=80)
        start:str=Field(max_length=10)
        end:str=Field(max_length=10)
        quantity:int=Field(ge=1,le=20)
        guests:int=Field(ge=1,le=100)
        method:str=Field(max_length=12)
        request_id:str=Field(min_length=16,max_length=80)
        expected_amount:int=Field(ge=100,le=10_000_000)
    class InventoryInput(Input):
        start:str=Field(max_length=10)
        end:str=Field(max_length=10)
        quantity:int|None=Field(default=None,ge=0,le=99999)
    class Bill(Input):
        record_id:str=Field(max_length=80)
        buyer_id:str=Field(max_length=32)
        amount:int=Field(ge=100,le=10_000_000)
        note:str=Field(min_length=3,max_length=300)
    class Action(Input):
        action:str=Field(max_length=32)
    def scope(r): return r.record_id if r.kind=="booking" else "platform"
    def payment_provider(r):
        if r.method!="online":return "manual"
        return "Cashfree" if cashfree.handles(r) else "Razorpay"
    def payment_credentials(db,r):
        return cashfree.credentials(cashfree.order_mode(r),db=db,revision=cashfree.order_revision(r),legacy=True) if cashfree.handles(r) else gateway.credentials(scope(r))
    def refund_confirmed(db,r):
        return cashfree.refund_confirmed(r,db) if cashfree.handles(r) else gateway.refund_confirmed(scope(r),r)
    def ensure_payment(db,r,create=False):
        if cashfree.handles(r):return cashfree.ensure(db,r,origin,create)
        # Preserve pre-switch payment reconciliation, but never issue a new
        # Razorpay payment link for local sponsorships.
        return gateway.ensure(scope(r),r,origin,create=create and r.kind!="local_ad")
    def cancel_payment(db,r):
        if cashfree.handles(r):return cashfree.cancel(r,db)
        return gateway.call(scope(r),"payment_links/"+r.provider_id+"/cancel","POST",{})
    def jsonrow(r,u):
        return {"id":r.id,"kind":r.kind,"title":r.title,"record_id":r.record_id,"offer_id":r.offer_id,"start":r.start,"end":r.end,"quantity":r.quantity,"guests":r.guests,"amount":r.amount,"method":r.method,"provider":payment_provider(r),"status":r.status,"payment_url":r.payment_url if u.id==r.buyer_id and r.status=="payment_pending" else "","seller":u.id==r.seller_id,"buyer":u.id==r.buyer_id,"payment_id":r.payment_id if u.role=="admin" or u.id==r.buyer_id or u.id==r.seller_id else "","created":r.created}
    def lock_record(db,id):
        # A write lock also serializes SQLite transactions. MySQL holds the row lock until commit.
        db.execute(update(Record).where(Record.id==id).values(version=Record.version))
        return db.scalar(select(Record).where(Record.id==id).with_for_update().execution_options(populate_existing=True))
    def lock_order(db,id,u):
        db.execute(update(Order).where(Order.id==id).values(updated=Order.updated))
        r=db.scalar(select(Order).where(Order.id==id).with_for_update().execution_options(populate_existing=True))
        if not r or (u.role!="admin" and u.id not in {r.buyer_id,r.seller_id}): fail(404,"Order not found")
        return r
    def available(db,record,x,days):
        result=[]
        for day in days:
            # Current locking read avoids stale MySQL repeatable-read snapshots.
            used=db.execute(select(OrderDay.quantity).join(Order,Order.id==OrderDay.order_id).where(OrderDay.record_id==record.id,OrderDay.offer_id==x["id"],OrderDay.day==day,Order.status.in_(HOLD)).with_for_update()).scalars().all()
            allowed=(not x.get("available_from") or day>=x["available_from"]) and (not x.get("available_until") or day<=x["available_until"])
            override=db.scalar(select(InventoryOverride).where(InventoryOverride.record_id==record.id,InventoryOverride.offer_id==x["id"],InventoryOverride.day==day).with_for_update())
            stock=min(x["quantity"],override.quantity) if override else x["quantity"]
            result.append({"day":day,"remaining":max(0,stock-sum(used)) if allowed else 0,"reserved":sum(used),"stock":stock if allowed else 0,"override":override.quantity if override else None})
        return result
    def transition(db,r,state):
        if r.status==state:return
        r.status=state;r.updated=now()
        if r.kind=="local_ad":
            from .sponsorship import sync_campaign
            sync_campaign(db,r,state,active)
            state=r.status
        if r.kind==onboarding.KIND and state=="paid":
            onboarding.sync_paid(db,r)
        for aid in {r.buyer_id,r.seller_id}-{None}:
            notify(db,aid,"Order update",r.title+" · "+state.replace("_"," "),"/live/#orders")
    def sync(db,r,result):
        pid,url=cashfree.verify(r,result) if cashfree.handles(r) else gateway.verify(r,result)
        r.provider_id=pid;r.payment_url=url;r.updated=now()
        status=result.get("status")
        paid=result.get("amount_paid")
        if status=="paid" and paid==r.amount:
            captured=[x for x in (result.get("payments") or []) if x.get("status")=="captured" and x.get("amount")==r.amount and re.fullmatch(r"cf_\d{1,64}" if cashfree.handles(r) else r"pay_[A-Za-z0-9]+",x.get("payment_id",""))]
            if len(captured)!=1: transition(db,r,"payment_review");return
            r.payment_id=captured[0]["payment_id"]
            if r.status in {"cancel_requested","refund_required","cancelled","expired"}:
                transition(db,r,"refund_required")
                if refund_confirmed(db,r): transition(db,r,"refunded")
            elif r.status!="completed":
                if r.status=="paid" and refund_confirmed(db,r): transition(db,r,"refunded")
                else: transition(db,r,"paid")
        elif status in {"expired","cancelled"} and paid==0 and not r.payment_id:
            transition(db,r,"expired" if status=="expired" else "cancelled")
        elif status=="partially_paid" or (status=="paid" and paid!=r.amount): transition(db,r,"payment_review")
        elif status not in {"created","issued"}: transition(db,r,"payment_review")
    def reconcile_one(db,r,create=False):
        if r.method!="online":return
        if r.status not in HOLD:return
        if not create and not r.attempted and not r.provider_id:
            if r.expires<=now(): transition(db,r,"expired")
            return
        if r.status=="refund_required" and refund_confirmed(db,r):
            transition(db,r,"refunded");return
        result=ensure_payment(db,r,create=create and r.status=="payment_pending" and r.expires>now()+300)
        if result is not None:
            sync(db,r,result)
        elif r.expires+120<=now() and not r.provider_id:
            # Confirmed absent by unique provider reference; no active link remains.
            transition(db,r,"expired")
    @app.get(P+"/availability/{record_id}/{offer_id}")
    def calendar(record_id:str,offer_id:str,start:str,end:str,db=Depends(db_dep)):
        a,b,days=dates(start,end);r=db.get(Record,record_id);x=offer(r,offer_id)
        if not active(db,r.owner_id): fail(404,"Business unavailable")
        require_verified_merchant(db,r)
        slots=available(db,r,x,days)
        return {"days":[{"day":s["day"],"remaining":s["remaining"]} for s in slots],"unit_amount":int(Decimal(x["price"])*100),"online":bool(gateway.credentials(record_id)),"capacity":x.get("capacity"),"unit":x["unit"]}
    @app.get(P+"/inventory/{record_id}/{offer_id}")
    def inventory(record_id:str,offer_id:str,start:str,end:str,u=Depends(actor),db=Depends(db_dep)):
        require_business_phone(db,u);a,b,days=dates(start,end)
        r=db.get(Record,record_id)
        if not r or (r.owner_id!=u.id and u.role!="admin"): fail(404,"Business unavailable")
        o=offer(r,offer_id)
        return {"days":available(db,r,o,days),"base":o["quantity"]}
    @app.put(P+"/inventory/{record_id}/{offer_id}")
    def set_inventory(record_id:str,offer_id:str,x:InventoryInput,u=Depends(actor),db=Depends(db_dep)):
        require_business_phone(db,u);a,b,days=dates(x.start,x.end)
        r=lock_record(db,record_id)
        if not r or (r.owner_id!=u.id and u.role!="admin"): fail(404,"Business unavailable")
        o=offer(r,offer_id)
        if x.quantity is not None and x.quantity>o["quantity"]: fail(422,"Override cannot exceed published stock")
        slots=available(db,r,o,days)
        if x.quantity is not None and any(x.quantity<s["reserved"] for s in slots): fail(409,"Cannot reduce stock below existing reservations")
        for day in days:
            row=db.get(InventoryOverride,(r.id,offer_id,day))
            if x.quantity is None:
                if row: db.delete(row)
            elif row: row.quantity=x.quantity
            else: db.add(InventoryOverride(record_id=r.id,offer_id=offer_id,day=day,quantity=x.quantity))
        db.commit();return {"ok":True}
    @app.post(P+"/bookings",status_code=201)
    def book(x:BookingInput,u=Depends(actor),db=Depends(db_dep)):
        if u.role=="admin": fail(403,"Use a traveler account to book")
        throttle(db,"book:"+u.id,20,3600)
        if x.method not in {"onsite","online"}: fail(422,"Choose payment method")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{16,80}",x.request_id): fail(422,"Invalid request ID")
        a,b,days=dates(x.start,x.end)
        # Serialize same-buyer requests and idempotency before locking stock.
        db.execute(update(Account).where(Account.id==u.id).values(created=Account.created))
        existing=db.scalar(select(Order).where(Order.buyer_id==u.id,Order.request_id==x.request_id).with_for_update())
        if existing:
            if (existing.record_id,existing.offer_id,existing.start,existing.end,existing.quantity,existing.guests,existing.method,existing.amount)!=(x.record_id,x.offer_id,x.start,x.end,x.quantity,x.guests,x.method,x.expected_amount): fail(409,"Request ID already used")
            return jsonrow(existing,u)
        r=lock_record(db,x.record_id);o=offer(r,x.offer_id)
        if not active(db,r.owner_id) or r.owner_id==u.id: fail(422,"Cannot book this business")
        require_verified_merchant(db,r)
        if x.method=="online" and not gateway.credentials(r.id): fail(503,"Online payment is not configured for this merchant")
        if o.get("capacity") and x.guests>o["capacity"]*x.quantity: fail(422,"Guest count exceeds capacity")
        amount=price(o,len(days),x.quantity)
        if amount!=x.expected_amount: fail(409,"Price changed; check the current total")
        if any(s["remaining"]<x.quantity for s in available(db,r,o,days)): fail(409,"Insufficient availability for these dates")
        state="confirmed" if x.method=="onsite" else "payment_pending"
        order=Order(id=uid(),kind="booking",buyer_id=u.id,seller_id=r.owner_id,record_id=r.id,offer_id=o["id"],title=r.published["title"]+" — "+o["name"],start=x.start,end=x.end,quantity=x.quantity,guests=x.guests,amount=amount,method=x.method,status=state,request_id=x.request_id,provider_id="",payment_id="",payment_url="",expires=now()+1800,created=now(),updated=now())
        db.add(order);db.flush()
        for day in days: db.add(OrderDay(order_id=order.id,record_id=r.id,offer_id=o["id"],day=day,quantity=x.quantity))
        notify(db,r.owner_id,"New booking",order.title+" · "+state.replace("_"," "),"/live/#orders")
        notify(db,u.id,"Booking created",order.title,"/live/#orders")
        db.commit();return jsonrow(order,u)
    def owned_onboarding(db,id,u,lock=False):
        if u.role!="business": fail(403,"Business account required")
        require_business_phone(db,u,allow_testing=True)
        r=lock_record(db,id) if lock else db.get(Record,id)
        if not r or r.kind!="businesses" or r.owner_id!=u.id: fail(404,"Business listing unavailable")
        return r
    def onboarding_view(db,r,u):
        orders=onboarding.latest(db,r)
        return {"amount":onboarding.AMOUNT,"due":onboarding.due(db,r),"ready":onboarding.ready(r),
            "configured":bool(cashfree.credentials(db=db)),"title":r.draft["title"],
            "order":jsonrow(orders[0],u) if orders else None}
    @app.get(P+"/business-onboarding/{id}")
    def onboarding_status(id:str,u=Depends(actor),db=Depends(db_dep)):
        return onboarding_view(db,owned_onboarding(db,id,u),u)
    @app.post(P+"/business-onboarding/{id}")
    def onboarding_order(id:str,u=Depends(actor),db=Depends(db_dep)):
        throttle(db,"business-onboarding:"+u.id,30,3600)
        r=owned_onboarding(db,id,u,True)
        if r.status=="archived":fail(409,"Archived business cannot be submitted")
        o=onboarding.create(db,r,u)
        db.commit()
        result=onboarding_view(db,r,u)
        if o:result["order"]=jsonrow(o,u)
        return result
    @app.get(P+"/orders")
    def my_orders(u=Depends(actor),db=Depends(db_dep)):
        return [jsonrow(r,u) for r in db.scalars(select(Order).where(or_(Order.buyer_id==u.id,Order.seller_id==u.id)).order_by(Order.created.desc(),Order.id).limit(200))]
    @app.get(P+"/admin/orders")
    def orders_admin(u=Depends(admin),db=Depends(db_dep)):
        return [jsonrow(r,u) for r in db.scalars(select(Order).order_by(Order.created.desc(),Order.id).limit(300))]
    @app.post(P+"/admin/ad-bills",status_code=201)
    def bill(x:Bill,u=Depends(admin),db=Depends(db_dep)):
        r=lock_record(db,x.record_id);buyer=db.get(Account,x.buyer_id)
        if not r or r.kind!="ads" or not buyer or buyer.role=="admin" or not active(db,buyer.id): fail(422,"Choose campaign and active advertiser account")
        if not gateway.credentials("platform"): fail(503,"Platform payment account not configured")
        if r.published is not None: fail(409,"Archive the campaign before issuing a new paid invoice")
        if not x.note.strip(): fail(422,"Enter billing description")
        if db.scalar(select(Order).where(Order.kind=="ad",Order.record_id==r.id,Order.status.in_(HOLD|{"completed"})).with_for_update()): fail(409,"An active or paid invoice already exists")
        item=Order(id=uid(),kind="ad",buyer_id=buyer.id,seller_id=None,record_id=r.id,offer_id="",title=r.draft["title"]+" — "+x.note.strip(),start="",end="",quantity=1,guests=0,amount=x.amount,method="online",status="payment_pending",request_id=uid(),provider_id="",payment_id="",payment_url="",expires=now()+86400*7,created=now(),updated=now())
        db.add(item);notify(db,buyer.id,"Advertising invoice",item.title,"/live/#orders");admin_event(db,u,r.id,"ad-invoice",str(x.amount));db.commit();return jsonrow(item,u)
    @app.post(P+"/orders/{id}/action")
    def order_action(id:str,x:Action,u=Depends(actor),db=Depends(db_dep)):
        throttle(db,"order-action:"+u.id,60,3600)
        r=lock_order(db,id,u);a=x.action
        if r.kind=="local_ad" and r.method!="online":fail(422,"Contact sponsorship support for manual payment changes")
        if u.id==r.seller_id: require_business_phone(db,u)
        if a=="pay":
            if u.id!=r.buyer_id or r.method!="online" or r.status!="payment_pending": fail(409,"Payment is not available")
            if r.kind=="local_ad" and not cashfree.handles(r):fail(409,"Previous Razorpay invoice: cancel or reconcile it before creating a new Cashfree sponsorship")
            if not payment_credentials(db,r): fail(503,"Online payment not configured")
            if not r.attempted:
                r.attempted=True;db.commit();r=lock_order(db,id,u)
                if r.status!="payment_pending": fail(409,"Order no longer payable")
            reconcile_one(db,r,True)
        elif a=="refresh":
            if r.method!="online": fail(422,"No online payment")
            reconcile_one(db,r)
        elif a=="cancel":
            if r.kind==onboarding.KIND and r.status!="payment_pending":fail(409,"Contact MPGhoomo support for paid onboarding refund requests")
            if u.id not in {r.buyer_id,r.seller_id} and u.role!="admin": fail(403,"Not permitted")
            if r.status=="confirmed" and r.method=="onsite": transition(db,r,"cancelled")
            elif r.status=="payment_pending":
                result=ensure_payment(db,r) if r.attempted else None
                if result is None:
                    if r.attempted and r.expires+120>now(): fail(409,"Payment link creation may be in progress. Reconcile before cancellation.")
                    transition(db,r,"cancelled")
                else:
                    sync(db,r,result)
                    if r.status=="payment_pending":
                        result=cancel_payment(db,r)
                        sync(db,r,result)
                    elif r.status=="paid": transition(db,r,"refund_required")
            elif r.status=="paid": transition(db,r,"refund_required")
            else: fail(409,"Order cannot be cancelled in its current state")
        elif a=="complete":
            if r.kind!="booking" or (u.id!=r.seller_id and u.role!="admin") or r.status not in {"confirmed","paid"} or str(today())<r.end: fail(409,"Only a finished booking may be completed by its owner")
            transition(db,r,"completed")
        else: fail(422,"Unknown order action")
        db.commit();return jsonrow(r,u)
    def reconcile(db):
        ids=list(db.scalars(select(Order.id).where(Order.method=="online",Order.status.in_({"payment_pending","refund_required","payment_review","cancel_requested"})).order_by(Order.updated).limit(100)))
        from .api import LocalSponsorship
        ids+=list(db.scalars(select(Order.id).join(LocalSponsorship,LocalSponsorship.order_id==Order.id).where(Order.kind=="local_ad",Order.method=="online",Order.status=="paid",LocalSponsorship.ends>now(),Order.updated<now()-3600).order_by(Order.updated).limit(20)))
        db.rollback();done=0
        for id in ids:
            try:
                db.execute(update(Order).where(Order.id==id).values(updated=Order.updated))
                r=db.scalar(select(Order).where(Order.id==id).with_for_update())
                if r and r.status in HOLD:
                    reconcile_one(db,r);r.updated=now();db.commit();done+=1
            except HTTPException: db.rollback()
        return done
    app.state.reconcile=reconcile
