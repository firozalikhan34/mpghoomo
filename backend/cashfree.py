"""Cashfree hosted payment links for new local sponsorship orders only.

All amounts are checked in integer paise. The provider mode is pinned on the
order, and a browser return never authorizes activation.
"""
import json
import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from fastapi import HTTPException

API_VERSION="2026-01-01"
MODES={"sandbox":"https://sandbox.cashfree.com/pg/","production":"https://api.cashfree.com/pg/"}
from . import payment_settings as settings

def env_mode():return os.getenv("CASHFREE_MODE","sandbox").strip().lower()
def mode(db=None):
    cfg=settings.state(db)
    return cfg["mode"] if cfg else env_mode()
def marker(db=None):
    cfg=settings.state(db)
    return "cashfree:"+mode(db)+(":"+cfg["revision"] if cfg and cfg.get("revision") else "")
def handles(row):return row.kind in {"local_ad","onboarding"} and re.fullmatch(r"cashfree:(?:sandbox|production)(?::[a-f0-9]{32})?",row.offer_id or "") is not None
def order_mode(row):return row.offer_id.split(":")[1]
def order_revision(row):
    parts=row.offer_id.split(":")
    return parts[2] if len(parts)==3 else None
def credentials(expected=None,*,db=None,revision=None,legacy=False):
    if revision:
        if db is None:return None
        entry=settings.setting(db,settings.KEY_PREFIX+revision)
        if not entry or not settings.allowed_mode(expected,entry.get("live_approved")):return None
        return settings.decrypt(db,revision,expected)
    cfg=None if legacy else settings.state(db)
    if cfg is not None:
        m=cfg.get("mode")
        if cfg.get("enabled") is not True or (expected and m!=expected) or not settings.allowed_mode(m,cfg.get("live_approved")):return None
        return settings.decrypt(db,cfg.get("revision"),m)
    m=env_mode()
    if os.getenv("CASHFREE_ENABLED")!="1" or m not in MODES or (expected and expected!=m):return None
    if os.getenv("APP_ENV")=="production" and m!="production":return None
    if m=="production" and os.getenv("CASHFREE_LIVE_APPROVED")!="1":return None
    key=os.getenv("CASHFREE_APP_ID","").strip();secret=os.getenv("CASHFREE_SECRET_KEY","").strip()
    if not key or not secret:return None
    return m,key,secret

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def call(row,path,method="GET",data=None,allow_missing=False,*,db=None):
    creds=credentials(order_mode(row),db=db,revision=order_revision(row),legacy=True)
    if not creds:raise HTTPException(503,"Cashfree payments are not configured for this order's environment")
    m,key,secret=creds
    headers={"x-client-id":key,"x-client-secret":secret,"x-api-version":API_VERSION,"Content-Type":"application/json","Accept":"application/json","x-request-id":str(uuid.uuid4())}
    if method=="POST":headers["x-idempotency-key"]=str(uuid.uuid5(uuid.NAMESPACE_URL,"mpghoomo:"+row.id+":"+path))
    try:
        req=Request(MODES[m]+path,method=method,data=json.dumps(data).encode() if data is not None else None,headers=headers)
        with build_opener(NoRedirect()).open(req,timeout=10) as response:
            result=json.loads(response.read(2_000_000))
        if not isinstance(result,(dict,list)):raise ValueError()
        return result
    except HTTPError as e:
        if allow_missing and method=="GET" and e.code==404:return None
        raise HTTPException(503,"Cashfree request unavailable. Verify the existing payment before retrying.") from None
    except (OSError,ValueError,TypeError):
        raise HTTPException(503,"Cashfree request unavailable. Verify the existing payment before retrying.") from None

def paise(value):
    try:
        if isinstance(value,bool) or value is None:raise ValueError()
        n=Decimal(str(value))*100
        if not n.is_finite() or n<0 or n!=n.to_integral_value():raise ValueError()
        return int(n)
    except (InvalidOperation,ValueError,TypeError,OverflowError):
        raise HTTPException(409,"Invalid Cashfree amount") from None

def valid_link(url,row):
    try:
        u=urlsplit(url);m=order_mode(row)
        hosts={"payments-test.cashfree.com"} if m=="sandbox" else {"payments.cashfree.com","pay.cashfree.com","cashfree.com"}
        # Cashfree may issue its branded short link in production.
        if m=="production":hosts.add("cfre.in")
        return u.scheme=="https" and u.hostname in hosts and not u.username and not u.password and u.port in (None,443) and not any(ch.isspace() for ch in url)
    except (ValueError,TypeError,AttributeError):return False

def path_id(value):
    value=str(value)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",value):raise HTTPException(409,"Invalid Cashfree reference")
    return quote(value,safe="")

def customer(db,row):
    from .api import Account,BusinessLoginPhone,VerifiedPhone,private_email
    user=db.get(Account,row.buyer_id)
    login=db.get(BusinessLoginPhone,row.buyer_id)
    verified=db.get(VerifiedPhone,row.buyer_id)
    phone=login.phone if login else verified.phone if verified else ""
    if not user or not re.fullmatch(r"\+91[6-9]\d{9}",phone):raise HTTPException(422,"Add your private login mobile in Account settings before online payment, or contact support")
    details={"customer_phone":phone[-10:]}
    if user.name.strip():details["customer_name"]=user.name.strip()[:100]
    if private_email(user.email):details["customer_email"]=user.email
    return details

def check_link(row,raw):
    if not isinstance(raw,dict) or raw.get("link_id")!=row.id or raw.get("link_currency")!="INR" or paise(raw.get("link_amount"))!=row.amount:raise HTTPException(409,"Cashfree link reference, currency or amount mismatch")
    raw_id=str(raw.get("cf_link_id",""))
    if not re.fullmatch(r"\d{1,64}",raw_id):raise HTTPException(409,"Invalid Cashfree link ID")
    pid="cf_"+raw_id
    if row.provider_id and row.provider_id!=pid:raise HTTPException(409,"Cashfree link ID mismatch")
    url=raw.get("link_url","")
    if not valid_link(url,row):raise HTTPException(409,"Invalid Cashfree payment URL")
    return pid,url

def paid_orders(row,db=None):
    orders=call(row,"links/"+path_id(row.id)+"/orders?status=PAID",db=db)
    if not isinstance(orders,list):raise HTTPException(503,"Unexpected Cashfree order response")
    result=[]
    for order in orders:
        if not isinstance(order,dict):raise HTTPException(503,"Unexpected Cashfree order response")
        if order.get("order_status")!="PAID":continue
        if order.get("link_id") not in (None,"",row.id):raise HTTPException(409,"Cashfree order belongs to another link")
        if order.get("order_currency")!="INR" or paise(order.get("order_amount"))!=row.amount:raise HTTPException(409,"Cashfree order amount or currency mismatch")
        result.append(path_id(order.get("order_id","")))
    return list(dict.fromkeys(result))

def captured_payments(row,db=None):
    result=[]
    for oid in paid_orders(row,db):
        payments=call(row,"orders/"+oid+"/payments",db=db)
        if not isinstance(payments,list):raise HTTPException(503,"Unexpected Cashfree payments response")
        for p in payments:
            if not isinstance(p,dict):raise HTTPException(503,"Unexpected Cashfree payment response")
            if p.get("payment_status")!="SUCCESS":continue
            if p.get("order_id")!=oid or p.get("payment_currency")!="INR" or paise(p.get("payment_amount"))!=row.amount:raise HTTPException(409,"Cashfree captured payment mismatch")
            if p.get("is_captured") is False:continue
            pid=str(p.get("cf_payment_id",""))
            if not re.fullmatch(r"\d{1,64}",pid):raise HTTPException(409,"Invalid Cashfree payment ID")
            result.append((oid,pid))
    return list(dict.fromkeys(result))

def snapshot(row,raw,db=None):
    pid,url=check_link(row,raw)
    status={"ACTIVE":"created","PAID":"paid","PARTIALLY_PAID":"partially_paid","EXPIRED":"expired","CANCELLED":"cancelled"}.get(raw.get("link_status"),"review")
    amount_paid=paise(raw.get("link_amount_paid"))
    payments=[]
    if status=="paid" and amount_paid==row.amount:
        payments=[{"payment_id":"cf_"+pid,"status":"captured","amount":row.amount} for _,pid in captured_payments(row,db)]
    elif status in {"expired","cancelled"}:
        # A link can close while an order is completing. Do not release a slot
        # based on a stale link status when a successful order exists.
        if paid_orders(row,db):status="review"
    if status=="created" and amount_paid:status="partially_paid"
    return {"id":pid,"short_url":url,"reference_id":row.id,"amount":row.amount,"currency":"INR","status":status,"amount_paid":amount_paid,"payments":payments}

def ensure(db,row,origin,create=False):
    raw=call(row,"links/"+path_id(row.id),allow_missing=True,db=db)
    if raw is None:
        if row.provider_id:raise HTTPException(503,"Existing Cashfree link could not be retrieved")
        if not create:return None
        raw=call(row,"links","POST",{"link_id":row.id,"link_amount":row.amount/100,"link_currency":"INR","link_purpose":row.title[:500],"customer_details":customer(db,row),"link_partial_payments":False,
            "link_expiry_time":datetime.fromtimestamp(row.expires,timezone.utc).isoformat(),
            "link_notify":{"send_sms":False,"send_email":False,"send_whatsapp":False},"link_auto_reminders":False,
            "link_meta":{"return_url":origin+"/live/?"+("business_onboarding=" if row.kind=="onboarding" else "local_sponsorship=")+quote(row.record_id,safe="")}},db=db)
    return snapshot(row,raw,db)

def verify(row,result):
    if not isinstance(result,dict) or result.get("reference_id")!=row.id or result.get("amount")!=row.amount or result.get("currency")!="INR":raise HTTPException(409,"Cashfree payment reference mismatch")
    pid=result.get("id","");url=result.get("short_url","")
    if not re.fullmatch(r"cf_\d{1,64}",pid) or (row.provider_id and row.provider_id!=pid) or not valid_link(url,row):raise HTTPException(409,"Cashfree payment link mismatch")
    return pid,url

def cancel(row,db=None):
    call(row,"links/"+path_id(row.id)+"/cancel","POST",db=db)
    return snapshot(row,call(row,"links/"+path_id(row.id),db=db),db)

def refund_confirmed(row,db=None):
    if not re.fullmatch(r"cf_\d{1,64}",row.payment_id or ""):return False
    payment=row.payment_id[3:]
    matches=[oid for oid,pid in captured_payments(row,db) if pid==payment]
    if len(matches)!=1:return False
    refunds=call(row,"orders/"+matches[0]+"/refunds",db=db)
    if not isinstance(refunds,list):raise HTTPException(503,"Unexpected Cashfree refund response")
    amounts={}
    for r in refunds:
        if not isinstance(r,dict):raise HTTPException(503,"Unexpected Cashfree refund response")
        if r.get("refund_status")!="SUCCESS" or str(r.get("cf_payment_id"))!=payment:continue
        if r.get("order_id")!=matches[0] or r.get("refund_currency")!="INR":raise HTTPException(409,"Cashfree refund reference mismatch")
        refund_id=str(r.get("cf_refund_id",""))
        if not refund_id:raise HTTPException(409,"Missing Cashfree refund ID")
        amount=paise(r.get("refund_amount"))
        if refund_id in amounts and amounts[refund_id]!=amount:raise HTTPException(409,"Cashfree refund amount mismatch")
        amounts[refund_id]=amount
    return sum(amounts.values())==row.amount
