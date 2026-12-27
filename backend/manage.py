"""Run from repository root: python -m backend.manage migrate|admin|seed|prune."""
import getpass
import os
import pyotp
from .mfa import encrypt
import json
import sys
from pathlib import Path
from sqlalchemy import select, delete
from .api import app, Base, Account, Record, RateBucket, LoginSession, MailToken, UsedPhoneReset, SupportTicket, AdminMFA, PH, EMAIL, TYPES, FIELDS, uid, now, reserved_email, migrate_business_login_phones
import secrets

def main():
    cmd=sys.argv[1] if len(sys.argv)>1 else ""
    if cmd=="preflight":
        from .preflight import report
        report(app);return
    if cmd=="migrate":
        migrate_business_login_phones(app.state.engine); print("Schema initialized; existing verified business mobiles linked"); return
    with app.state.factory() as db:
        if cmd=="admin":
            email=input("Administrator email: ").strip().lower()
            if not EMAIL.fullmatch(email) or reserved_email(email) or db.scalar(select(Account).where(Account.email==email)): raise SystemExit("Invalid or existing email")
            password=getpass.getpass("Password (12+ characters): ")
            if not 12<=len(password)<=128 or password!=getpass.getpass("Confirm: "): raise SystemExit("Password mismatch or invalid length")
            db.add(Account(id=uid(),email=email,password=PH.hash(password),name="Administrator",role="admin",invite_code=secrets.token_hex(12),referred_by=None,created=now()))
            db.commit(); print("Administrator created")
        elif cmd=="mfa":
            email=input("Administrator email: ").strip().lower()
            u=db.scalar(select(Account).where(Account.email==email,Account.role=="admin"))
            if not u: raise SystemExit("Administrator not found")
            key=os.getenv("APP_SECRET","")
            if len(key)<32: raise SystemExit("Configure APP_SECRET first")
            if db.get(AdminMFA,u.id) and input("Replace current MFA and revoke sessions? Type YES: ")!="YES": raise SystemExit("Cancelled")
            secret=pyotp.random_base32()
            print("Enter this secret in your authenticator app (TOTP, 6 digits, 30 seconds):",secret)
            code=getpass.getpass("Current authenticator code: ")
            if not pyotp.TOTP(secret).verify(code,valid_window=1): raise SystemExit("Invalid code; MFA not changed")
            row=db.get(AdminMFA,u.id)
            if row: row.encrypted_secret=encrypt(key,secret);row.last_counter=-1
            else: db.add(AdminMFA(account_id=u.id,encrypted_secret=encrypt(key,secret),last_counter=-1))
            db.execute(delete(LoginSession).where(LoginSession.account_id==u.id))
            db.commit();print("Administrator MFA configured; sessions revoked")
        elif cmd=="configure-weekstays-identity":
            from .api import SiteSetting
            if os.getenv("APP_ORIGIN","").rstrip("/") != "https://weekstays.in":
                raise SystemExit("Expected APP_ORIGIN=https://weekstays.in")
            identity={"operator_name":"Orcan AI","operator_address":"PU4, Vijay Nagar, Indore, Madhya Pradesh 452001, India","contact_email":"support@weekstays.com","contact_phone":"+919685045566"}
            row=db.get(SiteSetting,"site")
            current=dict(row.value or {}) if row else {}
            if row: row.value={**current,**identity}
            else: db.add(SiteSetting(key="site",value=identity))
            db.commit()
            print("Weekstays operator and support identity configured")
        elif cmd=="seed":
            path=Path(__file__).with_name("starter.json")
            raw=json.loads(path.read_text(encoding="utf-8"))
            count=0
            for kind in TYPES:
                for row in raw["records"].get(kind,[]):
                    if db.get(Record,row["id"]): continue
                    data={k:v for k,v in row.items() if k in FIELDS[kind] and v is not None and v!=""}
                    db.add(Record(id=row["id"],kind=kind,owner_id=None,status="draft",version=1,draft=data,published=None,updated=now(),review_note="Imported starter catalog; verify source and rights before publication."))
                    count+=1
            db.commit(); print(f"Imported {count} draft records")
        elif cmd=="publish-starter":
            from .starter_publish import run
            run(db)
        elif cmd=="publish-district-catalog":
            from .district_catalog import run
            run(db)
        elif cmd=="publish-district-photos":
            from .district_photos import run
            run(db,sys.argv[2:])
        elif cmd=="reconcile":
            print(f"Reconciled {app.state.reconcile(db)} payment records")
        elif cmd=="prune":
            db.execute(delete(LoginSession).where(LoginSession.expires<=now()))
            db.execute(delete(RateBucket).where(RateBucket.expires<=now()))
            db.execute(delete(MailToken).where(MailToken.expires<=now()))
            db.execute(delete(UsedPhoneReset).where(UsedPhoneReset.expires<=now()))
            db.execute(delete(SupportTicket).where(SupportTicket.status=="closed",SupportTicket.closed<now()-90*86400))
            db.commit(); print("Expired sessions and rate buckets removed")
        else: raise SystemExit("Use migrate, admin, mfa, seed, publish-starter, publish-district-catalog, publish-district-photos, reconcile, prune, configure-weekstays-identity or preflight")
if __name__=="__main__": main()
