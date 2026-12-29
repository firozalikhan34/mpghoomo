import {localize} from "./i18n.mjs";
// Production data projection. No sample catalog fallback on API failure.
import {places,videos} from "./places.mjs";
import {directoryGroup} from "./business-types.mjs";
import {request} from "./live/client.mjs";
export let liveCatalog=false,site={},account=null,events=[];
let records=[],journeys=new Map(),pending=new Set(),loadSequence=0,loading=null;
export const recordsOf=(kind,id)=>records.filter(r=>r.kind===kind&&(!id||r.data.destinationId===id));
const text=v=>typeof v==="string"?v:"";
const safe=v=>typeof v==="string"&&(/^[hH][tT][tT][pP][sS]:\/\/[^\s<>"']+$/.test(v)||/^\/api\/v1\/media\/[a-f0-9]{32}$/.test(v))?v:"";
export const sourcePhoto=d=>({url:safe(d.image)||"./assets/journey-pattern.svg",source:safe(d.photo_source)||safe(d.source)||"#credits",licenseUrl:safe(d.photo_license_url),caption:text(d.photo_title),note:text(d.photo_note),credit:d.image?text(d.credit)||"Published image":"MPGhoomo · illustration, no photo yet",license:(text(d.license).match(/^CC BY-SA ([\d.]+)$/)||[])[1]||"",rights:text(d.license),illustration:!safe(d.image)});
export function project(snapshot){
 if(!Array.isArray(snapshot?.records)||!snapshot.settings||typeof snapshot.settings!=="object")throw Error("Invalid catalog response");
 const rows=snapshot.records;
 if(rows.some(r=>!r||!/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$/.test(r.id)||!r.data||typeof r.data!=="object"))throw Error("Invalid catalog record");
 const destinations=rows.filter(r=>r.kind==="destinations").map(r=>{const d=localize(r.data),stops=rows.filter(x=>x.kind==="attractions"&&x.data.destinationId===r.id);return {id:r.id,name:text(d.title),name_en:text(r.data.title),hi:text(d.hindi),district:text(d.district),city:text(d.city),location:text(d.location),kind:text(d.category),tags:text(d.tags).split(",").map(x=>x.trim()).filter(Boolean),lat:d.latitude==null||d.latitude===""?null:Number(d.latitude),lon:d.longitude==null||d.longitude===""?null:Number(d.longitude),photo:sourcePhoto(d),headline:text(d.headline)||text(d.title),desc:text(d.description),things:stops.map(x=>text(localize(x.data).title)),tip:text(d.visit_tip)||"Confirm current access, prices and opening times before travel.",coordinateSource:safe(d.coordinate_source),coordinateScope:text(d.coordinate_scope),top:d.featured===true,hidden:d.hidden===true,source:safe(d.source)};});
 if(destinations.some(x=>!x.name||!((x.lat===null&&x.lon===null)||(Number.isFinite(x.lat)&&Number.isFinite(x.lon)&&Math.abs(x.lat)<=90&&Math.abs(x.lon)<=180))))throw Error("Invalid destination coordinates");
 const reels=rows.filter(r=>r.kind==="reels").flatMap(r=>{const d=r.data;let id;try{const u=new URL(d.source);if(["youtube.com","www.youtube.com","m.youtube.com"].includes(u.hostname))id=u.searchParams.get("v")||u.pathname.match(/^\/(?:shorts|embed|live)\/([\w-]{11})/)?.[1];else if(u.hostname==="youtu.be")id=u.pathname.slice(1).split("/")[0];}catch{}return /^[\w-]{11}$/.test(id||"")?[{id,name:text(d.title),creator:text(d.creator),place:text(d.destinationId),format:text(d.category),source:safe(d.source)}]:[];});
 return {destinations,reels,rows,settings:snapshot.settings};
}
export function applyCatalog(snapshot){const p=project(snapshot);places.splice(0,places.length,...p.destinations);videos.splice(0,videos.length,...p.reels);records=p.rows.map(r=>({...r,data:localize(r.data)}));site=p.settings;events=Array.isArray(snapshot.events)?snapshot.events:[];liveCatalog=true;}
export async function loadCatalog({force=false}={}){
 if(loading)return loading;
 if(liveCatalog&&!force)return;
 const seq=++loadSequence;
 const userPromise=request("/auth/me",{signal:AbortSignal.timeout(4000)}).then(async u=>({u,j:await request("/journey",{signal:AbortSignal.timeout(4000)})})).catch(e=>({u:null,j:[],error:e}));
 loading=(async()=>{
  const snapshot=await request("/catalog",{signal:AbortSignal.timeout(12000)});
  const {u,j,error}=await userPromise;
  if(error&&error.status!==401&&error.status!==403)console.warn("Account journey unavailable",error.message);
  if(seq!==loadSequence)return;
  applyCatalog(snapshot);account=u;journeys=new Map(j.map(x=>[x.destination_id,x]));
 })();
 try{return await loading;}finally{loading=null;}
}
export function cloudEntry(id){return journeys.get(id)||{destination_id:id,saved:false,visited:false};}
export const cloudSaved=()=>[...journeys.values()].filter(x=>x.saved).map(x=>x.destination_id);
export const cloudVisited=()=>[...journeys.values()].filter(x=>x.visited).map(x=>x.destination_id);
export async function updateCloud(id,fields){if(!account)return false;if(pending.has(id))return false;pending.add(id);try{const old=cloudEntry(id),data={saved:fields.saved??old.saved,visited:fields.visited??old.visited};const v=await request("/journey/"+encodeURIComponent(id),{method:"PUT",data});journeys.set(id,v);return true;}catch{return false;}finally{pending.delete(id);}}
export function projectedBusinesses(id){return recordsOf("businesses",id).map(r=>({id:r.id,name:r.data.title,category:directoryGroup(r.data.category),actualType:r.data.category,area:r.data.location,district:r.data.district,source:r.data.source||"./live/#listing/businesses/"+r.id,registered:r.inquiry_enabled,public_contact:r.data.public_contact||"",tags:[r.data.description].filter(Boolean),photo:r.data.image?sourcePhoto(r.data):null}));}
