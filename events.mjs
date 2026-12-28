import {language,t} from "./i18n.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safe=v=>typeof v==="string"&&/^https:\/\/[^\s<>"']+$/.test(v)?v:"";
const fmt=d=>new Date(d+"T00:00:00+05:30").toLocaleDateString(language()==="hi"?"hi-IN":"en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"Asia/Kolkata"});
export function renderEvents(events=[]){
 const list=events.filter(e=>e&&e.enabled&&safe(e.source_url)&&/^\d{4}-\d{2}-\d{2}$/.test(e.start_date)&&/^\d{4}-\d{2}-\d{2}$/.test(e.end_date));
 if(!list.length)return "";
 return '<section class="d-section mp-events" id="events" aria-labelledby="mp-events-heading"><div class="d-heading"><div><p class="d-kicker">CELEBRATE MADHYA PRADESH</p><h2 id="mp-events-heading">'+E(t("Events & festivals"))+'</h2><p>Discover cultural celebrations and plan your next visit.</p></div></div><div class="mp-event-grid">'+list.map(e=>'<article class="mp-event-card"><div class="mp-event-top"><span class="mp-event-status">'+E(t(e.status==="ongoing"?"Ongoing":"Upcoming"))+'</span><span>✦</span></div><p class="mp-event-date">'+E(fmt(e.start_date))+' – '+E(fmt(e.end_date))+'</p><h3>'+E(e.title)+'</h3><p class="mp-event-location">⌖ '+E(e.location)+'</p><p>'+E(e.description)+'</p><a class="mp-event-link" href="'+E(e.source_url)+'" target="_blank" rel="noopener noreferrer">'+E(t("Official event details"))+' ↗</a></article>').join("")+'</div></section>';
}
