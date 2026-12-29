"""Server-rendered public guides; content is exclusively published data."""
from html import escape
from urllib.parse import quote
import json

def e(x): return escape(str(x or ""),quote=True)
def link(url,title): return '<a href="'+e(url)+'">'+e(title)+'</a>'
def safe_link(url,title):
    return link(url,title) if isinstance(url,str) and url.startswith("https://") else ""
def guide(origin,path,title,description,body,ld=None,settings=None,og_image=""):
    from .legal import footer
    placement="destination" if path.startswith("/destinations/") and path!="/destinations/" else "articles" if path in {"/mp-weekend-planning.html","/heritage-travel-guide.html","/waterfall-safety.html","/local-crafts-guide.html"} else ""
    if placement: body+='<section data-adsterra="'+placement+'"></section><script type="module" src="/adsterra.mjs"></script>'
    url=origin+path
    settings=settings or {}
    brand=e(settings.get("name") or "MPGhoomo")
    logo=settings.get("logo") or ""
    logo_html=('<img class="g9-custom-logo" src="'+e(logo)+'" alt="'+brand+'">') if logo else '<img src="/assets/mark.svg" width="38" height="38" alt="">'+brand
    schema=json.dumps(ld or {"@context":"https://schema.org","@type":"WebPage","name":title,"url":url},ensure_ascii=False).replace("<","\\u003c")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      '<title>'+e(title)+' | MPGhoomo</title><meta name="description" content="'+e(description[:280])+'"><link rel="canonical" href="'+e(url)+'">'
      '<meta property="og:title" content="'+e(title)+'"><meta property="og:description" content="'+e(description[:280])+'"><meta property="og:url" content="'+e(url)+'">'
      +('<meta property="og:image" content="'+e(og_image)+'">' if og_image else '')+
      '<link rel="stylesheet" href="/growth.css"><script type="application/ld+json">'+schema+'</script></head><body class="g9-guide">'
      '<header class="g9-header"><a class="g9-brand" href="/">'+logo_html+'</a><nav>'+link("/destinations/","Destinations")+" "+link("/guides/","Travel guides")+" "+link("/guides/events/","Events & festivals")+" "+link("/#ai","Ghoomo AI")+" "+link("/travel-tips.html","Travel reading room")+'</nav></header>'
      '<main class="g9-wrap">'+body+'</main><footer class="g9-footer"><div>MPGhoomo · Source-linked published catalog. Confirm travel conditions before visiting.</div>'+footer()+'</footer><script type="module" src="/pageviews.mjs"></script></body></html>')
def cards(rows):
    return '<div class="g9-cards">'+''.join('<article>'+image(r["data"])+'<div><p class="g9-label">'+e(r["data"].get("district"))+'</p><h3>'+link("/destinations/"+quote(r["id"])+"/",r["data"]["title"])+'</h3><p>'+e(r["data"].get("description"))+'</p></div></article>' for r in rows)+'</div>'
def image(d):
    url=d.get("image","")
    if not (url.startswith("https://") or url.startswith("/api/v1/media/")): return ""
    return '<figure class="g9-image"><img src="'+e(url)+'" alt="'+e(d.get("title"))+'" loading="lazy"><figcaption>'+(safe_link(d.get("photo_source"),d.get("credit")) or e(d.get("credit")))+' · '+(safe_link(d.get("photo_license_url"),d.get("license")) or e(d.get("license")))+(' · '+e(d.get("photo_note")) if d.get("photo_note") else "")+'</figcaption></figure>'
def directory(origin,rows,category=None,settings=None):
    title=category or "Madhya Pradesh destinations"
    path="/destinations/" if category is None else "/guides/"+{"Nature":"nature","Heritage":"heritage","Spiritual":"spiritual","Hidden gems":"hidden-gems"}[category]+"/"
    return guide(origin,path,title,"Discover published local places and experiences in Madhya Pradesh.",'<section class="g9-panel"><h1>'+e(title)+'</h1><p>Explore our published tourism catalog.</p></section>'+cards(rows),settings=settings)
def destination(origin,r,children,settings=None):
    d=r["data"]; title=d["title"]; path="/destinations/"+quote(r["id"])+"/"
    body='<section class="g9-guide-hero"><div><p class="g9-label">'+e(d.get("district"))+'</p><p lang="hi">'+e(d.get("hindi"))+'</p><h1>'+e(title)+'</h1><p>'+e(d.get("description"))+'</p>'+link("/#place/"+r["id"],"Open interactive destination")+' · '+safe_link(d.get("source"),"Source")+'</div>'+image(d)+'</section>'
    if d.get("city") or d.get("location"):
        body+='<section class="g9-panel"><h2>Where to find this place</h2><p>'+e(d.get("city"))+' · '+e(d.get("district"))+'</p><p>'+e(d.get("location"))+'</p></section>'
    if d.get("visit_tip") or d.get("coordinate_source"):
        body+='<section class="g9-panel"><h2>Planning your visit</h2><p>'+e(d.get("visit_tip"))+'</p><p>'+e(d.get("coordinate_scope"))+' · '+safe_link(d.get("coordinate_source"),"Location reference")+'</p></section>'
    for kind,label in [("attractions","Things to see"),("gallery","Photo gallery"),("businesses","Local businesses"),("reels","Creator stories")]:
        if not any(x["kind"]==kind for x in children): continue
        body+='<section class="g9-panel"><h2>'+label+'</h2><div class="g9-cards">'+''.join('<article>'+image(x["data"])+'<div>'+('<p class="g9-label">Sponsored</p>' if x.get("sponsored") and kind=="businesses" else '')+'<h3>'+e(x["data"].get("title"))+'</h3><p>'+e(x["data"].get("description"))+'</p>'+(link("/live/#listing/businesses/"+x["id"],"View business") if kind=="businesses" and x.get("inquiry_enabled") else safe_link(x["data"].get("source"),"Original source"))+'</div></article>' for x in children if x["kind"]==kind)+'</div></section>'
    return guide(origin,path,title+" travel guide",d.get("description",""),body,{"@context":"https://schema.org","@type":"TouristDestination","name":title,"description":d.get("description"),"url":origin+path},settings=settings)
