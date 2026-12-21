import {liveCatalog,account,cloudVisited} from "./catalog-state.mjs";
// Stable public URLs and optional device-local sharing / passport tools.
import {places,cities,distanceKm} from "./places.mjs";
export const SITE_URL="https://firozalikhan34.github.io/mpghoomo/";
export const INVITE_KEY="mpghoomo.invite.v1",INCOMING_KEY="mpghoomo.invite.incoming.v1",PASSPORT_KEY="mpghoomo.passport.v1";
const valid=id=>places.some(p=>p.id===id);
export const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export const destinationURL=id=>valid(id)?SITE_URL+"destinations/"+id+"/":SITE_URL;
export const guideURL=id=>collections.some(c=>c.id===id)?SITE_URL+"guides/"+id+"/":SITE_URL+"guides/";
export const collections=[
{id:"hidden-gems",title:"Hidden gems in Madhya Pradesh",hi:"अनदेखा मध्य प्रदेश",description:"Discover village landscapes, railway heritage and lesser-known corners of the starter catalog.",ids:places.filter(p=>p.hidden).map(p=>p.id)},
{id:"heritage",title:"Historical places in Madhya Pradesh",hi:"इतिहास और विरासत",description:"Explore forts, palaces, rock paintings and historic monuments in MP.",ids:places.filter(p=>p.kind==="Heritage").map(p=>p.id)},
{id:"nature",title:"Nature escapes in Madhya Pradesh",hi:"प्रकृति की ओर",description:"Explore seasonal waterfalls, rivers, hills and reservoirs.",ids:places.filter(p=>p.kind==="Nature"||["choral","kalakund"].includes(p.id)).map(p=>p.id)},
{id:"spiritual",title:"Spiritual places in Madhya Pradesh",hi:"आस्था की यात्रा",description:"Explore temple architecture, sacred riverside traditions and Buddhist heritage.",ids:["ujjain","maheshwar","sanchi","khajuraho"]},
...["Indore","Bhopal"].map(city=>({id:"near-"+city.toLowerCase(),title:"Places to visit near "+city,hi:city==="Indore"?"इंदौर के आसपास":"भोपाल के आसपास",description:"Starter-catalog places within 100 km straight-line distance of "+city+". Road distances and travel times can differ.",city,ids:places.filter(p=>distanceKm(...cities[city],p)<=100).sort((a,b)=>distanceKm(...cities[city],a)-distanceKm(...cities[city],b)).map(p=>p.id)}))];
const codeOk=x=>typeof x==="string"&&/^[a-z0-9]{10,16}$/.test(x);
const local=s=>s===undefined?globalThis.localStorage:s,session=s=>s===undefined?globalThis.sessionStorage:s;
function get(s,k){try{return s.getItem(k)||""}catch{return ""}}
function put(s,k,v){try{s.setItem(k,v);return true}catch{return false}}
export function inviteCode(s){const store=local(s),old=get(store,INVITE_KEY);if(codeOk(old))return old;let code;try{code=Array.from(globalThis.crypto.getRandomValues(new Uint8Array(8)),x=>x.toString(16).padStart(2,"0")).join("");}catch{code=Array.from({length:16},()=>Math.floor(Math.random()*36).toString(36)).join("");}return put(store,INVITE_KEY,code)?code:"";}
export function inviteURL(id="",s){if(s===undefined&&liveCatalog&&account){return SITE_URL+"live/?via="+encodeURIComponent(account.invite_code)+"#register/traveler";}const code=inviteCode(s),url=id?destinationURL(id):SITE_URL;return code?url+"?via="+code:url;}
export function captureInvite(href,ls,ss){const query=String(href||"").split("#")[0].split("?")[1]||"",code=query.split("&").find(x=>x.startsWith("via="))?.slice(4)||"";if(!codeOk(code)||code===get(local(ls),INVITE_KEY)||get(session(ss),INCOMING_KEY))return false;return put(session(ss),INCOMING_KEY,code);}
export function incomingInvite(s){const code=get(session(s),INCOMING_KEY);return codeOk(code)?code:"";}
export function visitedIds(s){if(s===undefined&&liveCatalog&&account)return cloudVisited().filter(valid);try{const raw=JSON.parse(get(local(s),PASSPORT_KEY)||"{}");return places.filter(p=>raw?.[p.id]?.visited===true).map(p=>p.id)}catch{return []}}
export const badges=[
{id:"first",name:"First Footprint",hi:"पहला कदम",threshold:1},
{id:"three",name:"Weekend Explorer",hi:"यात्रा की शुरुआत",threshold:3},
{id:"six",name:"Heart of MP",hi:"मध्य प्रदेश का दिल",threshold:6},
{id:"all",name:"MP Discovery Trail",hi:"मेरा मध्य प्रदेश",threshold:places.length}];
export function passportSummary(ids){const set=new Set(Array.isArray(ids)?ids.filter(valid):[]),visited=places.filter(p=>set.has(p.id)),districts=[...new Set(visited.map(p=>p.district))];return {visited,districts,total:places.length,percent:places.length?Math.round(100*visited.length/places.length):0,badges:badges.map(b=>{const threshold=b.id==="all"?places.length:b.threshold;return {...b,threshold,earned:threshold>0&&visited.length>=threshold};})};}
export function postcardText(id,visited=false){const p=places.find(x=>x.id===id);return p?{title:p.name,hi:p.hi,district:p.district,kind:p.kind,headline:p.headline,url:destinationURL(id),label:visited?"MY MP TRAVEL MEMORY":"MY NEXT MP ESCAPE"}:null;}
export function shareMessage(id="",visited=false){const p=places.find(x=>x.id===id);return p?(visited?"A place in my MP travel passport: ":"Discover this corner of Madhya Pradesh: ")+p.name+" — "+p.headline:"Explore Madhya Pradesh with MPGhoomo. Free destination guides, hidden gems and local stories.";}
