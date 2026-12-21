"""Explicit operator-reviewed publication of the untouched editorial starter.
The preview's approved flag is an eligibility filter, NOT independent proof of rights.
"""
import json
from pathlib import Path
from collections import Counter
from sqlalchemy import select
from fastapi import HTTPException
from .api import Account,Record,Audit,FIELDS,validate_data,uid,now

ORDER=("destinations","attractions","gallery","businesses","creators","reels","knowledge")
def source_rows():
    return json.loads(Path(__file__).with_name("starter.json").read_text(encoding="utf-8"))["records"]

def starter_fields(kind,row):
    return {k:v for k,v in row.items() if k in FIELDS[kind] and v is not None and v!=""}

def publish_starter(db,actor,*,commit=False,show=print):
    if not actor or actor.role!="admin": raise ValueError("Administrator required")
    counts=Counter()
    try:
        for kind in ORDER:
            for seed in source_rows()[kind]:
                if seed.get("status")!="approved" or not seed.get("source"):
                    show("KEPT DRAFT (not eligible): "+seed["id"]);continue
                expected=starter_fields(kind,seed)
                r=db.scalar(select(Record).where(Record.id==seed["id"]).with_for_update())
                if not r or r.kind!=kind or r.owner_id is not None or r.published is not None or r.status!="draft" or r.version!=1 or r.draft!=expected:
                    show("SKIP (not an untouched starter draft): "+seed["id"]);continue
                # Validate exactly as normal review/publication does. All writes roll back on failure.
                try:
                    validate_data(kind,r.draft,db,actor,True)
                except HTTPException as e:
                    raise ValueError("Cannot publish "+r.id+": "+str(e.detail)) from e
                note="Initial editorial catalog release; operator confirms source and media-rights review."
                for action,status in (("submit","review"),("approve","approved"),("publish","approved")):
                    r.status=status;r.version+=1;r.updated=now();r.review_note=note
                    if action=="publish":
                        r.published=dict(r.draft);r.published_media_id=r.draft.get("mediaId") or None;r.published_destination_id=r.draft.get("destinationId") or None
                    db.add(Audit(id=uid(),actor_id=actor.id,record_id=r.id,action=action,version=r.version,at=now(),note=note))
                db.flush()
                counts[kind]+=1
                show(("PUBLISH "+kind+": " if commit else "ELIGIBLE "+kind+": ")+str(r.draft["title"])+" | "+str(r.draft.get("source","")))
                if not commit and r.draft.get("image"):
                    show("  Image: "+r.draft["image"]+" | "+str(r.draft.get("credit",""))+" | "+str(r.draft.get("license","")))
        if commit: db.commit()
        else: db.rollback()
        return dict(counts)
    except Exception:
        db.rollback();raise

def run(db):
    email=input("Administrator email: ").strip().lower()
    actor=db.scalar(select(Account).where(Account.email==email,Account.role=="admin"))
    if not actor: raise SystemExit("Administrator not found")
    print("Preview only. Existing database drafts, published edits and user-owned records will not be overwritten.")
    print("Review the original source links, image credits and license records below. The preview approval flag does not certify source accuracy or media rights.")
    counts=publish_starter(db,actor)
    print("Eligible: "+json.dumps(counts,ensure_ascii=False)+"; total="+str(sum(counts.values())))
    if not counts:return
    if input("Type PUBLISH only after confirming sources and rights: ")!="PUBLISH":
        print("Cancelled. No records changed.");return
    counts=publish_starter(db,actor,commit=True)
    print("Published: "+json.dumps(counts,ensure_ascii=False)+"; total="+str(sum(counts.values())))
