"""Admin-managed, encrypted, versioned Cashfree credentials."""
import base64, hashlib, hmac, json, os, re
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Depends, Request

CONFIG="cashfree_config"
KEY_PREFIX="cf_key_"
MODES={"sandbox","production"}

def crypt(db):
    secret=db.info.get("payment_settings_secret")
    if not secret:raise HTTPException(503,"Payment credential encryption unavailable")
    return Fernet(base64.urlsafe_b64encode(hmac.new(secret.encode(),b"mpghoomo:cashfree-config:v1",hashlib.sha256).digest()))

def setting(db,key):
    from .api import SiteSetting
    row=db.get(SiteSetting,key)
    return row.value if row else None

def state(db):
    return setting(db,CONFIG) if db is not None else None

def decrypt(db,revision,mode):
    if not re.fullmatch(r"[a-f0-9]{32}",revision or ""):return None
    row=setting(db,KEY_PREFIX+revision)
    if not row or row.get("mode")!=mode:return None
    try:
        data=json.loads(crypt(db).decrypt(row["ciphertext"].encode()))
        if not isinstance(data,dict) or not data.get("app_id") or not data.get("secret_key"):return None
        return mode,data["app_id"],data["secret_key"]
    except (InvalidToken,ValueError,KeyError,TypeError,AttributeError):
        return None

def allowed_mode(mode,approved):
    return mode in MODES and not (os.getenv("APP_ENV")=="production" and mode!="production") and (mode!="production" or approved is True)

def describe(db):
    from . import cashfree
    cfg=state(db)
    if cfg is None:
        mode=cashfree.env_mode()
        keys=bool(os.getenv("CASHFREE_APP_ID","").strip() and os.getenv("CASHFREE_SECRET_KEY","").strip())
        return {"source":"environment","enabled":os.getenv("CASHFREE_ENABLED")=="1","mode":mode,"live_approved":os.getenv("CASHFREE_LIVE_APPROVED")=="1","has_keys":keys,"configured":bool(cashfree.credentials(db=db))}
    mode=cfg.get("mode","sandbox")
    return {"source":"admin","enabled":cfg.get("enabled") is True,"mode":mode,"live_approved":cfg.get("live_approved") is True,"has_keys":bool(decrypt(db,cfg.get("revision"),mode)),"configured":bool(cashfree.credentials(db=db))}

def install(app,P,db_dep,admin,throttle,admin_event,password_valid):
    from .api import SiteSetting,uid
    @app.get(P+"/admin/cashfree-settings")
    def get_config(u=Depends(admin),db=Depends(db_dep)):
        return describe(db)
    @app.put(P+"/admin/cashfree-settings")
    async def save_config(request:Request,u=Depends(admin),db=Depends(db_dep)):
        throttle(db,"cashfree-settings:"+u.id,8,3600)
        raw=bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw)>12000:raise HTTPException(413,"Configuration exceeds size limit")
        try:x=json.loads(raw)
        except (ValueError,UnicodeError):raise HTTPException(422,"Invalid payment configuration") from None
        if not isinstance(x,dict) or set(x)-{"enabled","mode","live_approved","app_id","secret_key","password"}:raise HTTPException(422,"Invalid payment configuration")
        password=x.get("password")
        if not isinstance(password,str) or not 1<=len(password)<=128 or not password_valid(u,password):raise HTTPException(401,"Incorrect administrator password")
        mode=x.get("mode");enabled=x.get("enabled");approved=x.get("live_approved")
        if mode not in ("sandbox","production") or type(enabled)!=bool or type(approved)!=bool:raise HTTPException(422,"Choose valid payment mode and status")
        app_id=x.get("app_id","");secret_key=x.get("secret_key","")
        if not isinstance(app_id,str) or not isinstance(secret_key,str):raise HTTPException(422,"Invalid credentials")
        app_id=app_id.strip();secret_key=secret_key.strip()
        if bool(app_id)!=bool(secret_key) or any(len(v)>512 or any(ord(ch)<33 or ord(ch)>126 for ch in v) for v in (app_id,secret_key)):
            raise HTTPException(422,"Enter both Cashfree keys, or leave both blank to retain saved keys")
        from . import cashfree
        previous=state(db) or {}
        revision=previous.get("revision","")
        if not app_id:
            if revision and previous.get("mode")==mode:
                if not decrypt(db,revision,mode):raise HTTPException(422,"Stored keys cannot be decrypted; enter both keys again")
                # A production approval change creates a new version, leaving old orders intact.
                if previous.get("live_approved")!=approved:
                    _,app_id,secret_key=decrypt(db,revision,mode)
            elif not previous and mode==cashfree.env_mode() and os.getenv("CASHFREE_APP_ID","").strip() and os.getenv("CASHFREE_SECRET_KEY","").strip():
                app_id=os.environ["CASHFREE_APP_ID"].strip();secret_key=os.environ["CASHFREE_SECRET_KEY"].strip();revision=""
            elif revision or enabled:raise HTTPException(422,"Enter both keys for the selected mode")
            else:revision=""
        if enabled and not allowed_mode(mode,approved):raise HTTPException(422,"Enable approved production payments on production, or use sandbox on a test deployment")
        if app_id:
            revision=uid()
            ciphertext=crypt(db).encrypt(json.dumps({"app_id":app_id,"secret_key":secret_key}).encode()).decode()
            db.add(SiteSetting(key=KEY_PREFIX+revision,value={"mode":mode,"live_approved":approved,"ciphertext":ciphertext}))
        if enabled and not revision:raise HTTPException(422,"Cashfree keys are required")
        value={"enabled":enabled,"mode":mode,"live_approved":approved,"revision":revision}
        st=db.get(SiteSetting,CONFIG)
        if st:st.value=value
        else:db.add(SiteSetting(key=CONFIG,value=value))
        admin_event(db,u,"cashfree","payment-settings","Configuration updated; credentials not logged")
        from sqlalchemy.exc import IntegrityError
        try:db.commit()
        except IntegrityError:db.rollback();raise HTTPException(409,"Configuration changed concurrently; reload") from None
        return describe(db)
