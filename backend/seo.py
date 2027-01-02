"""Server-rendered public guides; content is exclusively published data."""
from html import escape
from urllib.parse import quote
import json
import re
from . import geo

def e(x): return escape(str(x or ""),quote=True)
def link(url,title): return '<a href="'+e(url)+'">'+e(title)+'</a>'
def safe_link(url,title):
    return link(url,title) if isinstance(url,str) and url.startswith("https://") else ""
def guide(origin,path,title,description,body,ld=None,settings=None,og_image="",geo_details=None):
    from .legal import footer
    placement="destination" if path.startswith("/destinations/") and path!="/destinations/" else "articles" if path in {"/mp-weekend-planning.html","/heritage-travel-guide.html","/waterfall-safety.html","/local-crafts-guide.html"} else ""
    if placement: body+='<section data-adsterra="'+placement+'"></section><script type="module" src="/adsterra.mjs"></script>'
    url=origin+path
    settings=settings or {}
    brand=e(settings.get("name") or "MPGhoomo")
    logo=settings.get("logo") or ""
    logo_html=('<img class="g9-custom-logo" src="'+e(logo)+'" alt="'+brand+'">') if logo else '<img src="/assets/mark.svg" width="38" height="38" alt="">'+brand
    schema=json.dumps(ld or {"@context":"https://schema.org","@type":"WebPage","name":title,"url":url},ensure_ascii=False).replace("<","\\u003c")
    graph=json.dumps(geo.page_graph(origin,path,title,description,settings,ld,geo_details),ensure_ascii=False).replace("<","\\u003c")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      '<title>'+e(title)+' | MPGhoomo</title><meta name="description" content="'+e(description[:280])+'"><link rel="canonical" href="'+e(url)+'">'
      '<meta property="og:title" content="'+e(title)+'"><meta property="og:description" content="'+e(description[:280])+'"><meta property="og:url" content="'+e(url)+'">'
      +('<meta property="og:image" content="'+e(og_image)+'">' if og_image else '')+
      '<link rel="stylesheet" href="/growth.css"><script type="application/ld+json">'+schema+'</script><script type="application/ld+json">'+graph+'</script></head><body class="g9-guide">'
      '<header class="g9-header"><a class="g9-brand" href="/">'+logo_html+'</a><nav>'+link("/destinations/","Destinations")+" "+link("/guides/","Travel guides")+" "+link("/guides/events/","Events & festivals")+" "+link("/#ai","Ghoomo AI")+" "+link("/travel-tips.html","Travel reading room")+'</nav></header>'
      '<main class="g9-wrap">'+body+'</main><footer class="g9-footer"><div>MPGhoomo · Source-linked published catalog. Confirm travel conditions before visiting. '+link("/guides/media-credits/","Photo and video credits")+'</div>'+footer()+'</footer><script type="module" src="/pageviews.mjs"></script></body></html>')
def cards(rows):
    return '<div class="g9-cards">'+''.join('<article>'+image(r["data"])+'<div><p class="g9-label">'+e(r["data"].get("district"))+'</p><h3>'+link("/destinations/"+quote(r["id"])+"/",r["data"]["title"])+'</h3><p>'+e(r["data"].get("description"))+'</p></div></article>' for r in rows)+'</div>'
def image(d):
    url=d.get("image","")
    if not (url.startswith("https://") or url.startswith("/api/v1/media/")): return ""
    return '<figure class="g9-image"><img src="'+e(url)+'" alt="'+e(d.get("title"))+'" loading="lazy"></figure>'
def directory(origin,rows,category=None,settings=None):
    title=category or "Madhya Pradesh destinations"
    path="/destinations/" if category is None else "/guides/"+{"Nature":"nature","Heritage":"heritage","Spiritual":"spiritual","Hidden gems":"hidden-gems"}[category]+"/"
    return guide(origin,path,title,"Discover published local places and experiences in Madhya Pradesh.",'<section class="g9-panel"><h1>'+e(title)+'</h1><p>Explore our published tourism catalog.</p></section>'+cards(rows),settings=settings)
def destination(origin,r,children,settings=None,modified=""):
    d=r["data"]; title=d["title"]; path="/destinations/"+quote(r["id"])+"/"
    body='<section class="g9-guide-hero"><div><p class="g9-label">'+e(d.get("district"))+'</p><p lang="hi">'+e(d.get("hindi"))+'</p><h1>'+e(title)+'</h1><p>'+e(d.get("description"))+'</p>'+link("/#place/"+r["id"],"Open interactive destination")+' · '+safe_link(d.get("source"),"Source")+'</div>'+image(d)+'</section>'
    body='<nav aria-label="Breadcrumb">'+link("/","Home")+' / '+link("/destinations/","Destinations")+' / '+e(title)+'</nav>'+body
    facts=[(label,geo.value(d,key)) for key,label,_ in geo.TRAVEL_FIELDS if geo.value(d,key)]
    if facts:
        body+='<section class="g9-panel"><h2>Travel facts</h2><dl>'+''.join('<dt>'+e(label)+'</dt><dd>'+e(value)+'</dd>' for label,value in facts)+'</dl><p>Confirm current timings, access and prices before travel.</p></section>'
    author=geo.value(d,"editor_name")
    verified=geo.checked_date(d.get("verified_on")) if geo.source_url(d) else ""
    if author or verified or modified:
        body+='<section class="g9-panel"><h2>Editorial information</h2>'
        if author: body+='<p>Editor: '+e(author)+'</p>'
        if verified: body+='<p>Source last checked: <time datetime="'+e(verified)+'">'+e(verified)+'</time> · '+safe_link(geo.source_url(d),"Supporting source")+'</p>'
        if modified: body+='<p>Recorded publication update: <time datetime="'+e(modified)+'">'+e(modified)+'</time></p>'
        body+='</section>'
    if d.get("description_hi"):
        body+='<section class="g9-panel" lang="hi"><h2>'+e(d.get("title_hi") or d.get("hindi") or title)+' – यात्रा जानकारी</h2><p>'+e(d["description_hi"])+'</p></section>'
    if "Indore weekend" in (d.get("tags") or ""):
        body+='<p>'+link("/guides/near-indore/","More places to visit near Indore")+'</p>'
    if d.get("city") or d.get("location"):
        body+='<section class="g9-panel"><h2>Where to find this place</h2><p>'+e(d.get("city"))+' · '+e(d.get("district"))+'</p><p>'+e(d.get("location"))+'</p></section>'
    if d.get("visit_tip") or d.get("coordinate_source"):
        body+='<section class="g9-panel"><h2>Planning your visit</h2><p>'+e(d.get("visit_tip"))+'</p><p>'+e(d.get("coordinate_scope"))+' · '+safe_link(d.get("coordinate_source"),"Location reference")+'</p></section>'
    for x in children:
        if x["kind"]=="knowledge":
            k=x["data"]
            body+='<section class="g9-panel"><h2>'+e(k.get("title"))+'</h2><p>'+e(k.get("description"))+'</p>'
            if k.get("description_hi"): body+='<p lang="hi">'+e(k["description_hi"])+'</p>'
            body+=safe_link(k.get("source"),"Travel information source")+'</section>'
    for kind,label in [("attractions","Things to see"),("gallery","Photo gallery"),("businesses","Local businesses"),("reels","Creator stories")]:
        if not any(x["kind"]==kind for x in children): continue
        body+='<section class="g9-panel"><h2>'+label+'</h2><div class="g9-cards">'+''.join('<article>'+image(x["data"])+'<div>'+('<p class="g9-label">Sponsored</p>' if x.get("sponsored") and kind=="businesses" else '')+'<h3>'+e(x["data"].get("title"))+'</h3><p>'+e(x["data"].get("description"))+'</p>'+(link("/live/#listing/businesses/"+x["id"],"View business") if kind=="businesses" and x.get("inquiry_enabled") else safe_link(x["data"].get("source"),"Original source"))+'</div></article>' for x in children if x["kind"]==kind)+'</div></section>'
    seo_title=title+" travel guide"
    if "Indore weekend" in (d.get("tags") or "") and (d.get("headline") or "").startswith(title):
        seo_title=d["headline"]
    meta=(d.get("description") or "").strip()
    # Prefer a concise factual excerpt instead of truncating a word.
    if len(meta)>160: meta=meta[:157].rsplit(" ",1)[0]+"…"
    qa=geo.questions(d,children)
    body+='<section class="g9-panel" id="faq"><h2>Frequently asked questions</h2>'+''.join('<h3>'+e(q)+'</h3><p>'+e(a)+'</p>' for q,a in qa)+'</section>'
    return guide(origin,path,seo_title,meta,body,geo.destination_schema(origin,path,d,children),settings=settings,og_image=geo.absolute_image(origin,d.get("image")),geo_details=(d,children,modified))


def media_credits(origin,rows,events,settings=None):
    """Central, public attribution register, including every published event edition."""
    path="/guides/media-credits/"
    names={r["id"]:r["data"].get("title","") for r in rows if r["kind"]=="destinations"}
    items=[];seen=set()
    def add(title,context,url,author="",licence="",source="",licence_url="",note=""):
        if not isinstance(url,str) or not (url.startswith("https://") or re.fullmatch(r"/api/v1/media/[a-f0-9]{32}",url)):return
        if author in ("Published image","MPGhoomo · illustration, no photo yet"):author=""
        key=(title,context,url,author,licence,source,licence_url,note)
        if key in seen:return
        seen.add(key)
        if not licence_url:
            m=re.fullmatch(r"CC BY(-SA)? ([\d.]+)",licence or "",re.I)
            if m:licence_url="https://creativecommons.org/licenses/"+("by-sa" if m.group(1) else "by")+"/"+m.group(2)+"/"
        details=[]
        if author:details.append("Creator: "+e(author))
        if licence or licence_url:details.append(safe_link(licence_url,licence or "Licence") or e(licence))
        details.append(link(url,"View image"))
        if source:details.append(safe_link(source,"Original source"))
        items.append('<article class="g9-media-credit"><p class="g9-label">'+e(context)+'</p><h3>'+e(title)+'</h3><p>'+" · ".join(filter(None,details))+'</p>'+('<p>'+e(note)+'</p>' if note else '')+'</article>')
    for r in rows:
        d=r["data"]
        title=d.get("title","")
        context=" / ".join(filter(None,[r["kind"].title(),names.get(d.get("destinationId"))]))
        args=(d.get("credit",""),d.get("license",""),d.get("photo_source") or d.get("source",""),d.get("photo_license_url",""),d.get("photo_note",""))
        add(d.get("photo_title") or title,context,d.get("image",""),*args)
        for mid in d.get("mediaIds") or []:
            if isinstance(mid,str) and re.fullmatch(r"[a-f0-9]{32}",mid):
                add(title,context,"/api/v1/media/"+mid,*args)
        for offer in d.get("offers") or []:
            if isinstance(offer,dict):
                add(offer.get("name") or title,context+" / "+title,offer.get("image",""),offer.get("credit",""),offer.get("license",""),offer.get("photo_source",""),offer.get("photo_license_url",""))
    for event in events:
        add(event["title"],"Events & festivals"+(" / destination photograph" if event.get("image_kind")=="destination" else ""),event.get("image_url",""),event.get("image_credit",""),"",event.get("image_source",""),event.get("image_license_url",""))
    video_items=[]
    for r in rows:
        if r["kind"]=="reels":
            d=r["data"];original=safe_link(d.get("source"),d.get("title") or "Original video")
            if original:video_items.append('<li>'+original+(' · '+e(d.get("creator")) if d.get("creator") else "")+'</li>')
    body='<section class="g9-panel"><h1>Photo &amp; video credits</h1><p>Image authors, source links, licences and recorded modifications are listed here, rather than underneath each destination card. Images may be resized or cropped for display. Copyright remains with the respective owners.</p><p>'+link("/editorial-policy.html","Editorial and copyright policy")+' · '+link("/contact.html","Contact us about an image")+'</p></section><section class="g9-panel"><h2>Photographs and artwork</h2><div class="g9-media-credit-list">'+("".join(items) or '<p>No published image credits yet.</p>')+'</div></section>'
    if video_items:body+='<section class="g9-panel"><h2>Creator videos</h2><ul>'+"".join(video_items)+'</ul></section>'
    return guide(origin,path,"Photo & video credits","Image attribution, licences and original media sources for the published MPGhoomo catalog.",body,settings=settings)
