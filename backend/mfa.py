"""TOTP admin authentication. Encrypted secret at rest, replay counter persisted."""
import hashlib
import base64
import time
import hmac
import re
import pyotp
from cryptography.fernet import Fernet, InvalidToken

def cipher(app_secret):
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("mpghoomo-mfa:"+app_secret).encode()).digest()))

def encrypt(app_secret,secret):
    return cipher(app_secret).encrypt(secret.encode()).decode()

def verify_code(app_secret,encrypted,code,last_counter,at=None):
    if not isinstance(code,str) or not re.fullmatch(r"\d{6}",code): return None
    try: secret=cipher(app_secret).decrypt(encrypted.encode()).decode()
    except (InvalidToken,ValueError): return None
    totp=pyotp.TOTP(secret);counter=int(time.time() if at is None else at)//30
    for n in (counter,counter-1,counter+1):
        if n>last_counter and hmac.compare_digest(totp.at(n*30),code): return n
    return None
