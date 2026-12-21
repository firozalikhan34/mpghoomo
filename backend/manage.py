"""Run from repository root: python -m backend.manage migrate|admin|seed|prune."""
import getpass
import json
import sys
from pathlib import Path
from sqlalchemy import select, delete
from .api import app, Base, Account, Record, RateBucket, LoginSession, PH, EMAIL, TYPES, FIELDS, uid, now
import secrets

def main():
    cmd=sys.argv[1] if len(sys.argv)>1 else ""
    if cmd=="migrate":
        # Initial schema only. Later releases require versioned migrations.
        Base.metadata.create_all(app.state.engine); print("V10 schema initialized"); return
    with app.state.factory() as db:
        if cmd=="admin":
            email=input("Administrator email: ").strip().lower()
            if not EMAIL.fullmatch(email) or db.scalar(select(Account).where(Account.email==email)): raise SystemExit("Invalid or existing email")
            password=getpass.getpass("Password (12+ characters): ")
            if not 12<=len(password)<=128 or password!=getpass.getpass("Confirm: "): raise SystemExit("Password mismatch or invalid length")
            db.add(Account(id=uid(),email=email,password=PH.hash(password),name="Administrator",role="admin",invite_code=secrets.token_hex(12),referred_by=None,created=now()))
            db.commit(); print("Administrator created")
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
        elif cmd=="prune":
            db.execute(delete(LoginSession).where(LoginSession.expires<=now()))
            db.execute(delete(RateBucket).where(RateBucket.expires<=now()))
            db.commit(); print("Expired sessions and rate buckets removed")
        else: raise SystemExit("Use migrate, admin, seed or prune")
if __name__=="__main__": main()
