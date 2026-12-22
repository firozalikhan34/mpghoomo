"""Razorpay hosted payment links. Separate merchant and platform credentials."""
import os
import re
import json
import base64
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from fastapi import HTTPException

def credentials(scope):
    if os.getenv("PAYMENTS_ENABLED")!="1": return None
    if scope=="platform":
        v={"key_id":os.getenv("RAZORPAY_KEY_ID",""),"key_secret":os.getenv("RAZORPAY_KEY_SECRET","")}
    else:
        try: v=json.loads(Path(os.environ["RAZORPAY_MERCHANTS_FILE"]).read_text()).get(scope,{})
        except (OSError,ValueError,KeyError): return None
    if not isinstance(v,dict): return None
    key,secret=v.get("key_id",""),v.get("key_secret","")
    if not isinstance(key,str) or not re.fullmatch(r"rzp_(?:test|live)_[A-Za-z0-9]+",key) or not isinstance(secret,str) or not secret: return None
    if os.getenv("APP_ENV")=="production" and not key.startswith("rzp_live_"): return None
    if key.startswith("rzp_live_") and os.getenv("PAYMENTS_LIVE_APPROVED")!="1": return None
    return key,secret

def call(scope,path,method="GET",data=None):
    creds=credentials(scope)
    if not creds: raise HTTPException(503,"Online payment is not configured for this merchant")
    auth=base64.b64encode((":".join(creds)).encode()).decode()
    try:
        req=Request("https://api.razorpay.com/v1/"+path,method=method,data=json.dumps(data).encode() if data is not None else None,headers={"Authorization":"Basic "+auth,"Content-Type":"application/json","Accept":"application/json"})
        with urlopen(req,timeout=8) as response:
            result=json.loads(response.read(2_000_000))
        if not isinstance(result,dict): raise ValueError()
        return result
    except Exception as e:
        raise HTTPException(503,"Payment provider unavailable; retry status reconciliation before paying again") from e

def valid_link(url):
    try:
        u=urlsplit(url)
        return u.scheme=="https" and u.hostname in {"rzp.io","razorpay.com","rzp.in","pay.razorpay.com"} and not u.username and not u.password
    except (ValueError,TypeError): return False

def find(scope,reference):
    data=call(scope,"payment_links?"+urlencode({"reference_id":reference}))
    rows=data.get("payment_links",data.get("items"))
    if not isinstance(rows,list): raise HTTPException(503,"Unexpected provider response")
    matches=[x for x in rows if x.get("reference_id")==reference]
    if len(matches)>1: raise HTTPException(409,"Duplicate provider links; operator review required")
    return matches[0] if matches else None

def ensure(scope,row,origin,create=False):
    if row.kind=="local_ad":create=False
    if row.provider_id: return call(scope,"payment_links/"+row.provider_id)
    existing=find(scope,row.id)
    if existing or not create: return existing
    return call(scope,"payment_links","POST",{"amount":row.amount,"currency":"INR","reference_id":row.id,"accept_partial":False,"description":"MPGhoomo "+("booking" if row.kind=="booking" else "advertising invoice")+" "+row.id,"expire_by":row.expires,"notify":{"sms":False,"email":False},"reminder_enable":False,"callback_url":origin+"/live/"+("?local_sponsorship="+row.record_id if row.kind=="local_ad" else ""),"callback_method":"get"})

def verify(row,result):
    if not isinstance(result,dict) or result.get("reference_id")!=row.id or result.get("amount")!=row.amount or result.get("currency")!="INR": raise HTTPException(409,"Payment reference or amount mismatch")
    pid=result.get("id","")
    if not isinstance(pid,str) or not re.fullmatch(r"plink_[A-Za-z0-9]+",pid) or (row.provider_id and row.provider_id!=pid): raise HTTPException(409,"Payment link mismatch")
    url=result.get("short_url","")
    if not valid_link(url): raise HTTPException(409,"Invalid provider payment URL")
    return pid,url

def refund_confirmed(scope,row):
    if not row.payment_id: return False
    r=call(scope,"payments/"+row.payment_id)
    return r.get("id")==row.payment_id and r.get("currency")=="INR" and r.get("amount")==row.amount and r.get("amount_refunded")==row.amount and r.get("refund_status")=="full"
