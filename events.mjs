import {language,t} from "./i18n.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safe=v=>typeof v==="string"&&(/^https:\/\/[^\s<>"']+$/.test(v)||/^\/api\/v1\/media\/[a-f0-9]{32}$/.test(v))?v:"";
const https=v=>typeof v==="string"&&/^https:\/\/[^\s<>"']+$/.test(v)?v:"";
const fmt=d=>new Date(d+"T00:00:00+05:30").toLocaleDateString(language()==="hi"?"hi-IN":"en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"Asia/Kolkata"});
export const eventPath=id=>"/guides/events/"+encodeURIComponent(id)+"/";
function photo(e){
 const url=safe(e.image_url),location=e.image_kind==="destination",credit=E(e.image_credit||""),source=https(e.image_source),license=https(e.image_license_url);
 const caption=location?"Destination photo (not the festival itself)":"Event image";
 return '<figure class="mp-event-figure">'+(url?'<a class="mp-event-photo" href="'+E(eventPath(e.id))+'" aria-label="'+E(e.title)+'"><img class="mp-event-image" src="'+E(url)+'" alt="'+E(location?(e.image_credit||e.location):e.title)+'" loading="lazy" decoding="async"></a><figcaption>'+E(caption)+(credit?" · "+(source?'<a href="'+E(source)+'" target="_blank" rel="noopener noreferrer">'+credit+'</a>':credit):"")+(license?' · <a href="'+E(license)+'" target="_blank" rel="noopener noreferrer">'+E(license==="https://creativecommons.org/licenses/by-sa/4.0/"?"CC BY-SA 4.0":"Licence")+'</a>':"")+'</figcaption>':'<a class="mp-event-art" href="'+E(eventPath(e.id))+'"><small>MPGHOOMO / EVENT GUIDE</small><strong>'+E(e.title)+'</strong><span>'+E(fmt(e.start_date))+' – '+E(fmt(e.end_date))+'</span></a>')+'</figure>';
}
export function renderEvents(events=[]){
 const list=events.filter(e=>e&&e.enabled&&/^[a-zA-Z0-9_-]{1,80}$/.test(e.id)&&/^\d{4}-\d{2}-\d{2}$/.test(e.start_date)&&/^\d{4}-\d{2}-\d{2}$/.test(e.end_date)&&e.status!=="completed");
 if(!list.length)return "";
 return '<section class="d-section mp-events" id="events" aria-labelledby="mp-events-heading"><div class="mp-events-head"><div><p class="d-kicker">CELEBRATE MADHYA PRADESH</p><h2 id="mp-events-heading">'+E(t("Events & festivals"))+'</h2><p>Discover cultural celebrations and plan your next visit.</p></div><a class="d-outline" href="/guides/events/">'+E(t("View all events"))+' →</a></div><div class="mp-event-grid">'+list.map(e=>'<article class="mp-event-card">'+photo(e)+'<div class="mp-event-copy"><div class="mp-event-top"><span class="mp-event-status">'+E(t(e.status==="ongoing"?"Ongoing":"Upcoming"))+'</span><span>✦</span></div><p class="mp-event-date">'+E(fmt(e.start_date))+' – '+E(fmt(e.end_date))+'</p><h3><a href="'+E(eventPath(e.id))+'">'+E(language()==="hi"&&e.hindi_title?e.hindi_title:e.title)+'</a></h3><p class="mp-event-location">⌖ '+E(e.location)+'</p><p>'+E(e.description)+'</p><a class="mp-event-link" href="'+E(eventPath(e.id))+'">'+E(t("View event details"))+' →</a></div></article>').join("")+'</div></section>';
}
