"""Public trust and editorial pages, sharing the static preview content."""
import json
from pathlib import Path
from . import seo

DATA=json.loads((Path(__file__).resolve().parent.parent/"trust-content.json").read_text(encoding="utf-8"))
VERSION=DATA["version"]
PAGES={p["slug"]:p for p in DATA["pages"]}
TOPICS=("General feedback","Destination correction","Business / creator listing","Booking / refund","Privacy / grievance","Copyright","Advertising","Accessibility")
def href(path):
    return path if path.startswith("https://") else "/"+path
def footer():
    return '<nav class="g9-trust-links" aria-label="About, support and policies">'+''.join(seo.link(href(p),l) for p,l in DATA["links"])+'</nav>'
def paths(): return ["/"+slug+".html" for slug in PAGES]
def support_form():
    return ('<section class="g9-panel"><h2>Send a private support request</h2><p>Your request goes to the site administrator, not a public forum. Do not send passwords, OTPs, identity documents or financial credentials.</p>'
            '<form id="support-form" action="/api/v1/support" method="post"><label>Your email<input name="email" type="email" autocomplete="email" required maxlength="254"></label><label>Topic<select name="topic" required><option value="">Choose a topic</option>'+''.join('<option>'+seo.e(t)+'</option>' for t in TOPICS)+'</select></label>'
            '<label>Message (include the page or order reference where relevant)<textarea name="message" rows="6" minlength="10" maxlength="2000" required></textarea></label><label class="trust-check"><input type="checkbox" name="consent" required> I have read the privacy policy and agree that my email and message may be used to handle this request.</label><p>'+seo.link("/privacy.html","Privacy policy")+'</p><button class="g9-btn" type="submit">Send private request</button></form><p id="trust-status" role="status" aria-live="polite"></p></section>')
def render(origin,d,kind):
    e=seo.e;p=PAGES[kind]
    complete=all(d.get(k) for k in ("operator_name","operator_address","contact_email"))
    identity=""
    if kind in {"about","contact","privacy","terms","refund-policy","disclaimer","cookies","editorial-policy","faq"}:
        identity='<section class="g9-panel trust-note"><h2>Operator & support</h2><p><strong>Operator:</strong> '+e(d.get("operator_name") or "Not yet configured")+'<br><strong>Address:</strong> '+e(d.get("operator_address") or "Not yet configured")+'<br><strong>Contact:</strong> '+(seo.link("mailto:"+d["contact_email"],d["contact_email"]) if d.get("contact_email") else "Use the private contact form")+'</p>'+seo.link("/contact.html","Contact / grievance channel")+(('<p><strong>Launch notice:</strong> actual operator details and legal review must be completed before public launch.</p>') if not complete else "")+'</section>'
    if identity:
        contact=[]
        if d.get("contact_phone"):contact.append(seo.link("tel:"+d["contact_phone"],"Call "+d["contact_phone"]))
        if d.get("contact_whatsapp"):contact.append(seo.link("https://wa.me/"+d["contact_whatsapp"].lstrip("+"),"WhatsApp "+d["contact_whatsapp"]))
        if contact:identity=identity.replace("</section>",'<p>'+" · ".join(contact)+'</p></section>')
    controls=""
    if kind=="cookies":
        controls='<section class="g9-panel"><h2>Manage optional preferences</h2><button type="button" class="g9-btn g9-outline" data-disable-ads>Turn off optional advertising</button> <button type="button" class="g9-btn g9-outline" data-enable-metrics>Allow usage counts</button> <button type="button" class="g9-btn g9-outline" data-disable-metrics>Turn off usage counts</button><p id="trust-status" role="status"></p></section>'
    if kind=="privacy": controls='<section class="g9-panel"><h2>Optional Adsterra advertising</h2><p>When you opt in, Adsterra and its advertising partners may process device, network and advertising identifiers and use cookies to deliver and measure ads. You can withdraw your choice on the Cookie choices page.</p><a href="https://adsterra.com/privacy-policy/">Adsterra privacy policy</a></section>'
    if kind=="contact": controls=support_form()
    body='<div class="trust-wrap"><nav class="g9-crumb" aria-label="Breadcrumb">'+seo.link("/","Home")+' / <span aria-current="page">'+e(p["title"])+'</span></nav><div class="trust-heading"><p class="g9-label">'+e(p["group"].upper())+' · MPGHOOMO</p><h1>'+e(p["title"])+'</h1><p class="trust-lead">'+e(p["desc"])+'</p><p class="g9-small">Content version · '+e(VERSION)+'</p></div>'+identity+'<div class="trust-layout"><article class="g9-panel trust-article">'+''.join('<section><h2>'+e(h)+'</h2><p>'+e(v.replace("The static GitHub Pages demonstration does not process real accounts or payments. ", "").replace("The demonstration cannot create real accounts, bookings or payments. ", "").replace("Google ads remain off in the preview and until", "Google ads remain off until"))+'</p></section>' for h,v in p["sections"])+'</article><aside class="g9-panel trust-aside"><h2>Useful links</h2><nav>'+''.join(seo.link(href(path),label) for path,label in p["links"])+'</nav><h3>MPGhoomo</h3>'+footer()+'</aside></div>'+controls+'</div>'
    if controls: body+='<script type="module" src="/trust-controls.mjs"></script>'
    return seo.guide(origin,"/"+kind+".html",p["title"],p["desc"],body,settings=d)
