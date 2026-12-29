"""Curated Wikimedia photographs for the district catalog. Run only as operator CLI.

Exact file names are selected from Commons file descriptions. Additional narrowly
matched searches are CANDIDATES, not independently verified photographs.
Review the printed file pages before publishing. Never use a search result's
thumbnail or a non-free image without the original license metadata.
"""
import hashlib
import io
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
from collections import Counter
import requests
from PIL import Image, ImageOps
from sqlalchemy import select
from .api import Account,AccountState,Audit,Media,Record,validate_data,uid,now

COMMONS="https://commons.wikimedia.org/w/api.php"
MAX_BYTES=8*1024*1024
PHOTO_NOTE="Resized and re-encoded for MPGhoomo; display cropping may occur."
UA="MPGhoomoPhotoImporter/1.0 (https://weekstays.in/contact.html; editorial media import)"
class SkipPhoto(ValueError): pass
class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]
    def handle_data(self,data): self.parts.append(data)
def plain(s):
    p=Text();p.feed(str(s or ""));return " ".join(" ".join(p.parts).split())
def field(md,key):
    return plain(md.get(key,{}).get("value",""))
def allowed_url(url,host):
    p=urlsplit(url)
    return p.scheme=="https" and p.hostname==host and not p.username and not p.password and p.port in (None,443)
def allowed_media(url):
    return any(allowed_url(url,host) for host in ("upload.wikimedia.org","thumb.wikimedia.org"))
def license_info(md):
    name=field(md,"LicenseShortName")
    author=field(md,"Attribution") or field(md,"Artist")
    url=field(md,"LicenseUrl").replace("http://","https://",1)
    if url.startswith("//"): url="https:"+url
    if name in {"CC0","CC0 1.0"}:
        name="CC0 1.0";expected="https://creativecommons.org/publicdomain/zero/1.0/"
    else:
        m=re.fullmatch(r"CC BY(-SA)? (1\.0|2\.0|2\.5|3\.0|4\.0)",name)
        if not m: raise SkipPhoto("unsupported or unclear reuse license")
        expected="https://creativecommons.org/licenses/by"+("-sa" if m[1] else "")+"/"+m[2]+"/"
    if not url or not allowed_url(url,"creativecommons.org") or not (url.rstrip("/")==expected.rstrip("/") or url.startswith(expected+"deed")):
        raise SkipPhoto("license URL does not match the permitted license")
    if not author or len(author)>300 or field(md,"Restrictions") not in {"","None","none"}:
        raise SkipPhoto("author credit or reuse restrictions need review")
    return author,name,expected

def manifest():
    data=json.loads(Path(__file__).with_name("district_photos.json").read_text(encoding="utf-8"))
    catalog=json.loads(Path(__file__).with_name("district_catalog.json").read_text(encoding="utf-8"))
    assert {p["id"] for p in data["places"]}=={p["id"] for p in catalog["records"]["destinations"]}
    assert len(data["places"])==len(catalog["records"]["destinations"])
    return data

def match_candidate(title,md,terms):
    # Search alone does not prove identity; require all subject/place groups in metadata.
    if re.search(r"\b(map|logo|flag|coat of arms|diagram|drawing|illustration|screenshot|poster|locator|stamp|chart|collage|painting|plan)\b",title,re.I):
        return False
    hay=plain(title.replace("_"," ")+" "+field(md,"ImageDescription")+" "+field(md,"ObjectName")).lower()
    return all(any(re.search(r"(?<!\w)"+re.escape(word.lower())+r"(?!\w)",hay) for word in group.split("|")) for group in terms)

def call(session,params):
    # Requests only the fixed Commons endpoint. No arbitrary URL input or browser-side search.
    time.sleep(.25)
    r=session.get(COMMONS,params={**params,"format":"json","formatversion":2,"maxlag":5},timeout=(8,22),allow_redirects=False)
    if r.status_code in (429,503):
        time.sleep(3)
        r=session.get(COMMONS,params={**params,"format":"json","formatversion":2,"maxlag":5},timeout=(8,22),allow_redirects=False)
    r.raise_for_status()
    if r.is_redirect: raise SkipPhoto("unexpected Commons redirect")
    data=r.json()
    if data.get("error"): raise SkipPhoto("Commons API: "+str(data["error"].get("code","error")))
    return data.get("query",{})

def file_info(session,title):
    if not title.startswith("File:"): raise SkipPhoto("not a Commons file")
    pages=call(session,{"action":"query","titles":title,"redirects":1,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata","iiurlwidth":1280}).get("pages",[])
    if len(pages)!=1 or pages[0].get("missing") or not pages[0].get("imageinfo"): raise SkipPhoto("file unavailable")
    p=pages[0];info=p["imageinfo"][0]
    if info.get("mime") not in {"image/jpeg","image/png","image/webp"}:
        raise SkipPhoto("not a supported raster photograph")
    if int(info.get("width",0))<450 or int(info.get("height",0))<300:
        raise SkipPhoto("source resolution too small")
    source=info.get("descriptionurl","")
    if not allowed_url(source,"commons.wikimedia.org") or "/wiki/File:" not in unquote(source):
        raise SkipPhoto("no original Commons file description")
    md=info.get("extmetadata",{})
    author,license,license_url=license_info(md)
    urls=[info.get("thumburl","")]
    if int(info.get("size",MAX_BYTES+1))<=MAX_BYTES and int(info.get("width",0))*int(info.get("height",0))<=12_000_000:
        urls.append(info.get("url",""))
    urls=[u for u in dict.fromkeys(urls) if u and allowed_media(u)]
    if not urls: raise SkipPhoto("no eligible Wikimedia image URL")
    return {"file":p["title"],"source":source,"credit":author,"license":license,"license_url":license_url,"urls":urls,"metadata":md}

def download(session,urls):
    last="image download failed"
    for url in urls:
        try:
            if not allowed_media(url): raise SkipPhoto("unexpected media host")
            with session.get(url,stream=True,timeout=(8,25),allow_redirects=False) as response:
                response.raise_for_status()
                if response.is_redirect or response.headers.get("Content-Type","").split(";")[0] not in {"image/jpeg","image/png","image/webp"}:
                    raise SkipPhoto("not an image response")
                if int(response.headers.get("Content-Length") or 0)>MAX_BYTES: raise SkipPhoto("image too large")
                raw=bytearray()
                for chunk in response.iter_content(65536):
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES: raise SkipPhoto("image too large")
            return optimize(bytes(raw))
        except (requests.RequestException,ValueError,OSError) as e: last=str(e)
    raise SkipPhoto(last)

def optimize(raw):
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in {"JPEG","PNG","WEBP"} or im.width*im.height>12_000_000 or min(im.size)<250:
                raise SkipPhoto("invalid image dimensions or format")
            im=ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1440,1440))
            buf=io.BytesIO();im.save(buf,"JPEG",quality=84,optimize=True)
            return buf.getvalue()
    except (OSError,Image.DecompressionBombError) as e:
        raise SkipPhoto("invalid photograph") from e

def eligible(r,item):
    return (r is not None and r.kind=="destinations" and r.owner_id is None and r.status=="approved"
            and r.published is not None and r.draft==r.published and not r.published_media_id
            and not r.published.get("image") and not r.published.get("mediaId")
            and r.published.get("title")==item["title"] and r.published.get("district")==item["district"])

def search_titles(session,search):
    hits=call(session,{"action":"query","list":"search","srnamespace":6,"srlimit":8,"srsearch":search["query"]}).get("search",[])
    return [h["title"] for h in hits if h.get("title","").startswith("File:")]

def prepare(session,items,*,exact_only=False,show=print):
    ready={}; failures={}; used=set()
    for item in items:
        found=[];errors=[]
        candidates=[(f["file"],f["caption"],False) for f in item["files"]]
        search=item.get("search")
        if not candidates and search and not exact_only:
            try:
                candidates=[(title,search["caption"],True) for title in search_titles(session,search)]
            except (requests.RequestException,ValueError) as e: errors.append(str(e))
        for title,caption,candidate in candidates:
            try:
                info=file_info(session,title)
                if info["file"] in used: raise SkipPhoto("file already used for another destination")
                if candidate and not match_candidate(info["file"],info["metadata"],search["terms"]):
                    raise SkipPhoto("location identity is not clear")
                content=download(session,info["urls"])
                # Retain only verified file metadata, never the third-party HTML.
                photo={k:info[k] for k in ("file","source","credit","license","license_url")}
                photo.update(caption=caption,content=content,candidate=candidate)
                found.append(photo);used.add(info["file"])
                show(("REVIEW CANDIDATE" if candidate else "READY")+" "+item["id"]+" | "+caption+" | "+photo["credit"]+" | "+photo["license"]+" | "+photo["source"])
                if candidate: break
            except (requests.RequestException,ValueError,OSError) as e:
                errors.append(title+": "+str(e))
        if found: ready[item["id"]]=(item,found)
        else: failures[item["id"]]=errors or ["no reviewed file selected"]
    return ready,failures

def photo_fields(photo,media_id):
    return {"mediaId":media_id,"credit":photo["credit"],"license":photo["license"],
            "photo_source":photo["source"],"photo_license_url":photo["license_url"],
            "photo_note":PHOTO_NOTE,"photo_title":photo["caption"]}

def publish(db,actor,ready,*,show=print):
    state=db.get(AccountState,actor.id) if actor else None
    if not actor or actor.role!="admin" or (state and state.suspended): raise ValueError("Active administrator required")
    counts=Counter()
    try:
        for id,(item,photos) in ready.items():
            r=db.scalar(select(Record).where(Record.id==id).with_for_update())
            if not eligible(r,item):
                show("SKIP changed or already photographed: "+id);continue
            ids=[id+"-photo-"+hashlib.sha256(p["file"].encode()).hexdigest()[:12] for p in photos]
            if any(db.get(Record,gid) for gid in ids):
                show("SKIP existing gallery records: "+id);continue
            note="Operator-approved Commons photo import; original source and license recorded."
            for i,(gid,photo) in enumerate(zip(ids,photos)):
                mid=uid();db.add(Media(id=mid,owner_id=actor.id,content=photo["content"],created=now()));db.flush()
                fields=photo_fields(photo,mid)
                if i==0:
                    data=validate_data("destinations",{**r.published,**fields},db,actor,True)
                    r.draft=dict(data);r.published=dict(data);r.published_media_id=mid;r.version+=1;r.updated=now()
                    db.add(Audit(id=uid(),actor_id=actor.id,record_id=id,action="photo-import",version=r.version,at=now(),note=note))
                    counts["covers"]+=1
                data=validate_data("gallery",{"title":photo["caption"],"destinationId":id,"category":"photo","location":item["district"]+", Madhya Pradesh","description":PHOTO_NOTE,"source":photo["source"],**fields},db,actor,True)
                db.add(Record(id=gid,kind="gallery",owner_id=None,status="approved",version=4,draft=data,published=dict(data),published_media_id=mid,published_destination_id=id,updated=now(),review_note=note))
                for action,version in (("submit",2),("approve",3),("publish",4)):
                    db.add(Audit(id=uid(),actor_id=actor.id,record_id=gid,action=action,version=version,at=now(),note=note))
                counts["gallery"]+=1
                db.flush()
            show("PUBLISHED "+id+" ("+str(len(photos))+" photographs)")
        db.commit();return dict(counts)
    except Exception:
        db.rollback();raise

def run(db,argv=()):
    email=input("Administrator email: ").strip().lower()
    actor=db.scalar(select(Account).where(Account.email==email,Account.role=="admin"))
    state=db.get(AccountState,actor.id) if actor else None
    if not actor or (state and state.suspended): raise SystemExit("Active administrator not found")
    aid=actor.id
    data=manifest(); items=[p for p in data["places"] if eligible(db.get(Record,p["id"]),p)]
    db.rollback()  # No open database transaction while remote files are fetched.
    if not items:
        print("No eligible published destinations without a cover. Import district catalog first if necessary.");return
    print("Finding reusable photographs for",len(items),"destinations. No database writes yet.")
    with requests.Session() as session:
        session.headers.update({"User-Agent":UA,"Accept":"application/json,image/jpeg,image/png,image/webp"})
        ready,failures=prepare(session,items,exact_only="--exact-only" in argv)
    print("Ready:",len(ready),"destinations;",sum(len(p) for _,p in ready.values()),"photographs")
    if failures:
        print("NO PHOTO (not published):")
        for id,errors in failures.items(): print(id,":",("; ".join(errors))[:500])
    if not ready: return
    print("Review the file links above, especially REVIEW CANDIDATE matches. Source descriptions are not a visual guarantee.")
    if input("Type PUBLISH only after verifying location and attribution: ")!="PUBLISH":
        print("Cancelled. No database changes.");return
    print("Published:",json.dumps(publish(db,db.get(Account,aid),ready)))
