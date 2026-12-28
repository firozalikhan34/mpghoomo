"""One-time platform onboarding fees; only provider-verified orders unlock review."""
from fastapi import HTTPException
from sqlalchemy import select, update
from . import cashfree

AMOUNT=24900  # INR, paise; never take amount from the browser.
NOTE="Business details saved. Pay the ₹249 one-time onboarding fee to submit for review."
KIND="onboarding"

def due(db,r):
    from .api import Account,Audit,Order
    if r.kind!="businesses" or not r.owner_id or r.published is not None:
        return False
    owner=db.get(Account,r.owner_id)
    if not owner or owner.role!="business":
        return False
    # Grandfather previously live listings, including archived/reopened ones.
    if db.scalar(select(Audit.id).where(Audit.record_id==r.id,Audit.action=="publish").limit(1)):
        return False
    return not bool(db.scalar(select(Order.id).where(
        Order.kind==KIND,Order.record_id==r.id,Order.buyer_id==r.owner_id,
        Order.method=="online",Order.amount==AMOUNT,
        Order.offer_id.like("cashfree:%"),Order.status=="paid",
        Order.payment_id.like("cf_%")).limit(1)))

def ready(r):
    return r.status!="archived" and (r.review_note==NOTE or r.status in {"review","approved"})

def sync_paid(db,order):
    """Called inside the verified commerce transition; no browser callback can mark paid."""
    from .api import Record,Account,Audit,uid,now,validate_data
    if order.kind!=KIND or order.status!="paid" or order.amount!=AMOUNT or not cashfree.handles(order) or not order.payment_id.startswith("cf_"):
        return
    db.execute(update(Record).where(Record.id==order.record_id).values(version=Record.version))
    r=db.scalar(select(Record).where(Record.id==order.record_id).with_for_update().execution_options(populate_existing=True))
    if not r or r.owner_id!=order.buyer_id or r.kind!="businesses" or r.status!="draft" or r.review_note!=NOTE:
        return
    u=db.get(Account,r.owner_id)
    if not u:return
    try:validate_data("businesses",r.draft,db,u,publish=True)
    except HTTPException:return  # Payment remains recorded; owner can correct and submit.
    r.status="review";r.review_note="";r.version+=1;r.updated=now()
    db.add(Audit(id=uid(),actor_id=u.id,record_id=r.id,action="submit",version=r.version,at=now(),note="Verified one-time business onboarding payment"))

def latest(db,r,locking=False):
    from .api import Order
    q=select(Order).where(Order.kind==KIND,Order.record_id==r.id,Order.buyer_id==r.owner_id).order_by(Order.created.desc(),Order.id.desc())
    if locking:q=q.with_for_update().execution_options(populate_existing=True)
    return list(db.scalars(q))

def create(db,r,u):
    from .api import Order,uid,now
    if not ready(r):raise HTTPException(409,"Complete and submit your business details first")
    if not due(db,r):return None
    existing=latest(db,r,True)
    # Do not create another link while an earlier payment may still settle.
    for o in existing:
        if o.status in {"payment_pending","payment_review","refund_required","cancel_requested","paid"}:
            return o
    if not cashfree.credentials(db=db):
        raise HTTPException(503,"Online onboarding payments are not configured. Your details are saved; contact support or try later.")
    t=now()
    o=Order(id=uid(),kind=KIND,buyer_id=u.id,seller_id=None,record_id=r.id,offer_id=cashfree.marker(db),
        title="One-time business onboarding — "+r.draft["title"][:150],start="",end="",quantity=1,guests=0,
        amount=AMOUNT,method="online",status="payment_pending",request_id=uid(),provider_id="",payment_id="",payment_url="",
        expires=t+86400,created=t,updated=t)
    db.add(o);db.flush()
    return o
