// Destination-local placement only. No persistent user identity or global ad injection.
import {visitSeed,shuffled} from "./discovery-variety.mjs";
import {request} from "./live/client.mjs";
export function rankSponsored(items,sponsors,seed=0){
 const byId=new Map(sponsors.map(s=>[s.business_id,s]));if(!byId.size)return items.map(item=>({item,sponsor:null}));
 const unique=[...new Map(items.map((x,i)=>[x.id||"__external_"+i,x])).values()];
 const candidates=shuffled(unique.filter(x=>byId.has(x.id)),seed,"local-sponsors");
 // Fixed, sparse placement. Short lists have one slot; large lists at most three.
 const positions=[0,3,7].filter(i=>i<unique.length).slice(0,candidates.length);
 const chosen=candidates.slice(0,positions.length),ids=new Set(chosen.map(x=>x.id)),regular=unique.filter(x=>!ids.has(x.id));
 let a=0,b=0;
 return unique.map((_,i)=>positions.includes(i)?{item:chosen[a++],sponsor:byId.get(chosen[a-1].id)}:{item:regular[b++],sponsor:null});
}
export const newSponsorSeed=visitSeed;
export const fetchSponsors=id=>request("/public-sponsorships/"+encodeURIComponent(id)).catch(()=>[]);
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export const sponsorAttrs=s=>s?' data-sponsor-ticket="'+E(s.ticket)+'"':"";
export const sponsorBadge=s=>s?'<span class="mp-local-sponsored">Sponsored</span>':"";
export function sponsorContacts(s,phone){
 if(!s||!/^\+91[6-9]\d{9}$/.test(phone||""))return "";
 return '<div class="mp-sponsor-contact"><a href="tel:'+E(phone)+'" data-sponsor-event="call">Call</a><a href="https://wa.me/'+E(phone.slice(1))+'" target="_blank" rel="noopener noreferrer" data-sponsor-event="whatsapp">WhatsApp</a></div>';
}
const observers=new WeakMap(),bound=new WeakSet(),seen=new WeakMap();
function consent(){try{return sessionStorage.getItem("mpghoomo.live.metrics")==="1";}catch{return false;}}
export function trackSponsors(root){
 if(!root)return;
 observers.get(root)?.disconnect();
 if(!seen.has(root))seen.set(root,new Set());
 const sent=seen.get(root);
 const send=(card,event)=>{if(!consent())return;const ticket=card.dataset.sponsorTicket,key=ticket+":"+event;if(!ticket||sent.has(key))return;sent.add(key);
 // keepalive allows a click to be counted when the visitor leaves the page.
 fetch("/api/v1/sponsorship-events",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({ticket,event}),credentials:"same-origin",keepalive:true}).catch(()=>{});
 };
 if(!bound.has(root)){bound.add(root);root.addEventListener("click",e=>{const link=e.target.closest("[data-sponsor-event]"),card=link?.closest("[data-sponsor-ticket]");if(card)send(card,link.dataset.sponsorEvent);});}
 if(typeof IntersectionObserver!=="undefined"){
  const observer=new IntersectionObserver(entries=>{for(const e of entries)if(e.isIntersecting&&e.intersectionRatio>=.5){if(!root.isConnected){observer.disconnect();return;}send(e.target,"impression");observer.unobserve(e.target);}}, {threshold:[.5]});
  observers.set(root,observer);root.querySelectorAll("[data-sponsor-ticket]").forEach(card=>observer.observe(card));
 }
}
