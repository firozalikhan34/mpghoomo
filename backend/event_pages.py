"""Server-rendered, crawlable event pages. No client-side redirect required."""
from datetime import date
from . import seo, festivals

DIRECTORY="/guides/events/"
STATUS={"ongoing":"Ongoing","upcoming":"Upcoming","completed":"Completed"}

def format_date(value):
    return date.fromisoformat(value).strftime("%d %b %Y").lstrip("0")

def dates(event):
    return format_date(event["start_date"])+" – "+format_date(event["end_date"])

def paragraphs(value):
    return "".join("<p>"+seo.e(line)+"</p>" for line in str(value or "").splitlines() if line.strip())

def image(event,hero=False):
    url=event.get("image_url")
    if not url:
        return '<div class="g9-event-art"><span>MPGHOOMO / EVENT GUIDE</span><strong>'+seo.e(event["title"])+'</strong><span>'+seo.e(dates(event))+'</span></div>'
    location=event.get("image_kind")=="destination"
    caption="Destination photo (not the festival itself)" if location else "Event image"
    credit=seo.safe_link(event.get("image_source"),event.get("image_credit") or "Image source") or seo.e(event.get("image_credit"))
    licence=seo.safe_link(event.get("image_license_url"),"CC BY-SA 4.0" if event.get("image_license_url")=="https://creativecommons.org/licenses/by-sa/4.0/" else "Image licence")
    return '<figure class="g9-event-image'+(' g9-event-cover' if hero else '')+'"><div class="g9-event-photo"><img '+('fetchpriority="high"' if hero else 'loading="lazy"')+' decoding="async" src="'+seo.e(url)+'" alt="'+seo.e((event.get("image_credit") or event["location"]) if location else event["title"])+'"></div><figcaption>'+caption+(' · '+credit if credit else '')+(' · '+licence if licence else '')+'</figcaption></figure>'

def status(event):
    return '<span class="g9-event-status g9-event-'+seo.e(event["status"])+'">'+STATUS[event["status"]]+'</span>'

def cards(events):
    if not events:return '<p>No events in this category right now. Check back for new festival announcements.</p>'
    return '<div class="g9-event-grid">'+''.join(
        '<article class="g9-event-card">'+image(e)+'<div class="g9-event-card-body">'+status(e)+'<p class="g9-event-dates">'+seo.e(dates(e))+'</p><h3>'+seo.link(festivals.public_path(e["id"]),e["title"])+'</h3><p class="g9-event-location">'+seo.e(e["location"])+'</p><p>'+seo.e(e["description"])+'</p><a class="g9-btn" href="'+seo.e(festivals.public_path(e["id"]))+'">View event details →</a></div></article>' for e in events)+'</div>'

def directory(origin,events,settings=None):
    active=[e for e in events if e["status"]!="completed"]
    past=[e for e in events if e["status"]=="completed"]
    body='<nav class="g9-crumb" aria-label="Breadcrumb">'+seo.link("/","Home")+' / Events &amp; festivals</nav><section class="g9-event-intro g9-panel"><p class="g9-label">CELEBRATE MADHYA PRADESH</p><h1>Events &amp; Festivals in Madhya Pradesh</h1><p>Explore ongoing and upcoming cultural festivals, music programmes, local celebrations and travel events. Find dates, schedules, venues and entry information in one place.</p></section><section class="g9-panel" id="upcoming"><h2>Ongoing &amp; upcoming events</h2>'+cards(active)+'</section><section class="g9-panel" id="past"><h2>Past festivals &amp; event archive</h2><p>Browse previous editions and their published programmes.</p>'+cards(past)+'</section>'
    ld={"@context":"https://schema.org","@type":"CollectionPage","name":"Events and Festivals in Madhya Pradesh","url":origin+DIRECTORY,"mainEntity":{"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":origin+festivals.public_path(e["id"]),"name":e["title"]} for i,e in enumerate(events)]}}
    return seo.guide(origin,DIRECTORY,"Madhya Pradesh Events & Festivals – Dates, Schedule & Upcoming Events","Discover upcoming Madhya Pradesh festivals, event dates, daily programmes, venues and entry details. Browse past festival editions.",body,ld,settings=settings)

def detail(origin,event,related,settings=None):
    e=event; path=festivals.public_path(e["id"])
    title=e["title"]+" – Dates, Schedule, Venue & Entry"
    description=(e["title"]+" in "+e["location"]+", "+dates(e)+". "+e["description"])[:270]
    body='<nav class="g9-crumb" aria-label="Breadcrumb">'+seo.link("/","Home")+' / '+seo.link(DIRECTORY,"Events & festivals")+' / '+seo.e(e["title"])+'</nav><article class="g9-panel g9-event-detail"><div class="g9-event-intro"><p class="g9-label">MADHYA PRADESH / EVENTS &amp; FESTIVALS</p>'+status(e)+'<h1>'+seo.e(e["title"])+'</h1>'+('<p class="g9-event-hindi" lang="hi">'+seo.e(e["hindi_title"])+'</p>' if e.get("hindi_title") else "")+'<p class="g9-event-lead">'+seo.e(e["description"])+'</p></div>'+image(e,hero=True)
    if e["status"]=="completed":
        body+='<p class="g9-event-notice">This edition has ended. The details below are retained as an archive; they are not a new event announcement.</p>'
    body+='<dl class="g9-event-facts"><div><dt>Festival dates</dt><dd>'+seo.e(dates(e))+'</dd></div><div><dt>Venue / location</dt><dd>'+seo.e(e["location"])+'</dd></div><div><dt>Entry</dt><dd>'+seo.e(e.get("entry_info") or ("Free entry" if e.get("admission")=="free" else "Check with the organiser"))+'</dd></div></dl>'
    if e.get("details"):body+='<section><h2>About '+seo.e(e["title"])+'</h2>'+paragraphs(e["details"])+'</section>'
    if e.get("schedule"):body+='<section><h2>Day-wise programme &amp; schedule</h2><ol class="g9-event-schedule">'+''.join('<li>'+seo.e(line)+'</li>' for line in e["schedule"].splitlines() if line.strip())+'</ol></section>'
    if e.get("visit_tips"):body+='<section><h2>Travel &amp; visit tips</h2>'+paragraphs(e["visit_tips"])+'</section>'
    body+='<section class="g9-event-questions"><h2>Frequently asked questions</h2><h3>When is '+seo.e(e["title"])+'?</h3><p>'+seo.e(dates(e))+'.</p><h3>Where is the event?</h3><p>'+seo.e(e["location"])+'.</p><h3>What is the entry fee?</h3><p>'+seo.e(e.get("entry_info") or ("Free entry." if e.get("admission")=="free" else "Confirm admission and booking details with the organiser."))+'</p></section>'
    if e.get("source_url"):body+='<section class="g9-event-source"><h2>Official programme &amp; source</h2><p>Schedules can change. Confirm current arrangements with the official event source.</p>'+seo.safe_link(e["source_url"],"Official event information ↗")+'</section>'
    body+='<div class="g9-event-actions"><a class="g9-btn" href="'+DIRECTORY+'">Explore all events →</a><a class="g9-btn g9-outline" href="/destinations/">Explore Madhya Pradesh destinations</a></div></article>'
    if related:body+='<section class="g9-panel"><h2>More events &amp; festivals</h2>'+cards(related[:3])+'</section>'
    # Each leaf page describes one real event, with dates and a location as shown.
    ld={"@context":"https://schema.org","@type":"Event","name":e["title"],"url":origin+path,"description":e["description"],"startDate":e["start_date"],"endDate":e["end_date"],"eventAttendanceMode":"https://schema.org/OfflineEventAttendanceMode","location":{"@type":"Place","name":e["location"],"address":{"@type":"PostalAddress","addressLocality":e.get("city") or e["location"],"addressRegion":"Madhya Pradesh","addressCountry":"IN"}}}
    if e["status"]!="completed":ld["eventStatus"]="https://schema.org/EventScheduled"
    cover=e.get("image_url") or ""
    absolute=origin+cover if cover.startswith("/") else cover
    if absolute and e.get("image_kind")!="destination":ld["image"]=[absolute]
    if e.get("admission") in ("free","paid"):ld["isAccessibleForFree"]=e["admission"]=="free"
    return seo.guide(origin,path,title,description,body,ld,settings=settings,og_image=absolute)
