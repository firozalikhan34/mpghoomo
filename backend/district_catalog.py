"""Additive district catalog release. Explicit review, no reset, no update of existing IDs."""
import json
from pathlib import Path
from collections import Counter
import unicodedata
from sqlalchemy import select
from .api import Account, AccountState, Audit, Record, validate_data, now, uid

ORDER=("destinations","attractions","knowledge")
def catalog():
    return json.loads(Path(__file__).with_name("district_catalog.json").read_text(encoding="utf-8"))

def validate_manifest(raw):
    seen=set()
    parents={r["id"] for r in raw["records"]["destinations"]}
    if len(raw["districts"])!=55 or len(set(raw["districts"]))!=55:
        raise ValueError("Expected 55 district names")
    for kind in ORDER:
        for row in raw["records"][kind]:
            id=row["id"]
            if id in seen: raise ValueError("Duplicate id: "+id)
            seen.add(id)
            if not row.get("source","").startswith("https://"): raise ValueError("Missing source: "+id)
            if kind=="destinations":
                if row["district"] not in raw["districts"]:
                    raise ValueError("Invalid district: "+id)
                lat,lon=row.get("latitude"),row.get("longitude")
                if lat is None and lon is None:
                    if not row.get("coordinate_scope"):
                        raise ValueError("Missing explanation for unverified map pin: "+id)
                elif lat is None or lon is None or not 21<=float(lat)<=27 or not 74<=float(lon)<=83 or not row.get("coordinate_source","").startswith("https://"):
                    raise ValueError("Invalid district/coordinate source: "+id)
                if any(d not in raw["districts"] for d in row.get("duplicate_districts",[])):
                    raise ValueError("Unknown duplicate-check district: "+id)
            elif row.get("destinationId") not in parents: raise ValueError("Invalid parent: "+id)
    return raw

def _name_key(value):
    # Preserve Hindi vowel signs and other Unicode marks while ignoring punctuation and spacing.
    text=unicodedata.normalize("NFKC",str(value or "")).casefold()
    return "".join(c for c in text if unicodedata.category(c)[0] in {"L","M","N"})

def _names(data):
    return {_name_key(data.get(k)) for k in ("title","hindi","title_hi")} - {""}

def find_duplicate(db,row):
    # New additive entries can declare known alternative spellings. Check both revisions,
    # including unpublished/admin-created records. Never overwrite or merge a match.
    if not row.get("duplicate_aliases"): return None
    names=_names(row)|{_name_key(a) for a in row["duplicate_aliases"]}
    districts={_name_key(d) for d in [row["district"],*row.get("duplicate_districts",[])]}
    for record in db.scalars(select(Record).where(Record.kind=="destinations")):
        for data in (record.draft,record.published):
            if data and _name_key(data.get("district")) in districts and names & _names(data):
                return record
    return None

def import_catalog(db,actor,*,commit=False,show=print):
    state=db.get(AccountState,actor.id) if actor else None
    if not actor or actor.role!="admin" or (state and state.suspended): raise ValueError("Active administrator required")
    raw=validate_manifest(catalog())
    counts=Counter(); skipped=Counter()
    try:
        for kind in ORDER:
            for row in raw["records"][kind]:
                id=row["id"]
                if db.get(Record,id):
                    skipped[kind]+=1
                    continue
                if kind=="destinations":
                    duplicate=find_duplicate(db,row)
                    if duplicate:
                        skipped[kind]+=1;show("SKIP matching destination: "+id+" | "+duplicate.id);continue
                if kind!="destinations":
                    parent=db.get(Record,row["destinationId"])
                    if not parent or parent.kind!="destinations" or parent.published is None:
                        skipped[kind]+=1;show("SKIP: parent not published for "+id);continue
                    # Do not attach newly curated children to an unrelated record with a colliding id.
                    original=next(x for x in raw["records"]["destinations"] if x["id"]==row["destinationId"])
                    if parent.owner_id is not None or parent.published.get("district")!=original["district"]:
                        skipped[kind]+=1;show("SKIP: existing parent differs for "+id);continue
                held=kind=="destinations" and row.get("review_only",False)
                data=validate_data(kind,{k:v for k,v in row.items() if k not in {"id","duplicate_aliases","duplicate_districts","review_only"}},db,actor,not held)
                if held:
                    note="Editorial hold: verify place identity, current visitor access and coordinates before publishing."
                    rec=Record(id=id,kind=kind,owner_id=None,status="draft",version=1,draft=data,published=None,
                               published_destination_id=None,published_media_id=None,updated=now(),review_note=note)
                    db.add(rec);db.flush()
                    db.add(Audit(id=uid(),actor_id=actor.id,record_id=id,action="import",version=1,at=now(),note=note))
                    counts["destinations_review_drafts"]+=1
                    show(("DRAFT " if commit else "REVIEW ONLY ")+data["district"]+" | "+data["title"])
                    continue
                note="District catalog "+raw["version"]+"; source-linked editorial entry; operator approved this import."
                rec=Record(id=id,kind=kind,owner_id=None,status="approved",version=4,draft=data,published=dict(data),
                           published_destination_id=data.get("destinationId") or None,published_media_id=None,updated=now(),review_note=note)
                db.add(rec);db.flush()
                for action,version in (("submit",2),("approve",3),("publish",4)):
                    db.add(Audit(id=uid(),actor_id=actor.id,record_id=id,action=action,version=version,at=now(),note=note))
                counts[kind]+=1
                if kind=="destinations": show(("ADD " if commit else "ELIGIBLE ")+data["district"]+" | "+data["title"]+" | "+data["source"]+" | coordinates: "+data["coordinate_source"])
        if commit: db.commit()
        else: db.rollback()
        return dict(counts),dict(skipped)
    except Exception:
        db.rollback();raise

def run(db):
    email=input("Administrator email: ").strip().lower()
    actor=db.scalar(select(Account).where(Account.email==email,Account.role=="admin"))
    if not actor: raise SystemExit("Administrator not found")
    print("This is an additive source-linked release. No photos are imported. Entries marked REVIEW ONLY will remain unpublished drafts. Existing records and user data will not be changed.")
    counts,skipped=import_catalog(db,actor)
    print("Eligible:",json.dumps(counts),"Skipped:",json.dumps(skipped),"Total:",sum(counts.values()))
    if not counts:return
    if input("Type PUBLISH to import and publish the new district records: ")!="PUBLISH":
        print("Cancelled. No records changed.");return
    counts,skipped=import_catalog(db,actor,commit=True)
    print("Published:",json.dumps(counts),"Skipped:",json.dumps(skipped),"Total:",sum(counts.values()))
