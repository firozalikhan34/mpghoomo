"""Firebase phone verification. Never accept browser-supplied 'verified' flags."""
import json
import os
import threading
import re
import time
from fastapi import HTTPException
_lock = threading.Lock()

def business_phone_required():
    # Owner OTP policy only. Administrator editorial review is independent.
    return os.getenv("BUSINESS_PHONE_OTP_REQUIRED", "1") != "0"

def web_config():
    try:
        raw = json.loads(os.getenv("FIREBASE_WEB_CONFIG", "{}"))
        project = os.getenv("FIREBASE_PROJECT_ID", "")
        keys = ("apiKey", "authDomain", "projectId", "appId")
        if not project or not isinstance(raw, dict) or raw.get("projectId") != project or not all(isinstance(raw.get(k), str) and raw[k] for k in keys):
            return None
        return {k: raw[k] for k in keys}
    except (ValueError, TypeError):
        return None

def verify_firebase(token):
    project = os.getenv("FIREBASE_PROJECT_ID", "")
    if not project or not web_config():
        raise HTTPException(503, "Mobile verification is not configured. Contact the administrator.")
    import firebase_admin
    from firebase_admin import auth
    try:
        with _lock:
            try: app = firebase_admin.get_app("mpghoomo-phone")
            except ValueError: app = firebase_admin.initialize_app(options={"projectId": project}, name="mpghoomo-phone")
        return auth.verify_id_token(token, app=app, check_revoked=True)
    except (auth.InvalidIdTokenError, auth.ExpiredIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError, ValueError):
        raise HTTPException(401, "Invalid or expired mobile verification. Request a new OTP.")
    except Exception:
        raise HTTPException(503, "Mobile verification service unavailable.")

def verified_claims(token, verifier=verify_firebase, include_auth_time=False):
    if not isinstance(token, str) or not 10 <= len(token) <= 8192:
        raise HTTPException(422, "Complete mobile OTP verification")
    claims = verifier(token)
    phone = claims.get("phone_number", "")
    uid = claims.get("uid", "")
    auth_time = claims.get("auth_time")
    if (not isinstance(phone, str) or not re.fullmatch(r"\+91[6-9]\d{9}", phone)
        or not isinstance(uid, str) or not 1 <= len(uid) <= 128
        or claims.get("firebase", {}).get("sign_in_provider") != "phone"
        or not isinstance(auth_time, int) or not 0 <= int(time.time())-auth_time <= 600):
        raise HTTPException(401, "A recent Indian mobile OTP verification is required.")
    return (uid, phone, auth_time) if include_auth_time else (uid, phone)
