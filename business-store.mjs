import {LIVE_MODE} from "./live-mode.mjs";
import {businessTypes,directoryGroup} from "./business-types.mjs";
// Browser-only business preview. No authentication or network writes.
export const BUSINESS_KEY="mpghoomo.business.v1";
export const categories=["Food & tea","Stay","Shop & craft","Guide & transport","Other"];
export const maxItems=12;
const txt=(v,n=100)=>String(v??"").trim().slice(0,n);
const idSafe=v=>/^[a-z0-9-]{1,80}$/.test(String(v||""))?String(v):"";
const image=v=>typeof v==="string"&&v.length<=280000&&/^data:image\/(?:jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(v)?v:"";
const phone=v=>{const s=txt(v,30).replace(/[\s()+-]/g,"");return /^[6-9]\d{9}$/.test(s)?"91"+s:/^91[6-9]\d{9}$/.test(s)?s:"";};
const uid=()=>globalThis.crypto?.randomUUID?.()||"b-"+Date.now().toString(36)+"-"+Math.random().toString(36).slice(2,10);
export function normalizeItem(v){if(!v||typeof v!=="object")return null;const name=txt(v.name,80),id=idSafe(v.id),price=txt(v.price,12);return !id||!name?null:{id,name,kind:v.kind==="Service"?"Service":"Product",description:txt(v.description,240),price:/^\d{1,7}(?:\.\d{1,2})?$/.test(price)?price:"",unit:txt(v.unit,35),quantity:/^\d{1,5}$/.test(String(v.quantity??""))?String(v.quantity):"",photo:image(v.photo),available:v.available!==false};}
export function normalizeShop(v){if(!v||typeof v!=="object")return null;const id=idSafe(v.id),name=txt(v.name,80),village=txt(v.village,100),district=txt(v.district,80);if(!id||!name||!village||!district||!(categories.includes(v.category)||businessTypes.includes(v.category)))return null;const seen=new Set(),items=(Array.isArray(v.items)?v.items:[]).map(normalizeItem).filter(x=>x&&!seen.has(x.id)&&seen.add(x.id)).slice(0,maxItems);return {id,name,category:v.category,village,district,destinationId:idSafe(v.destinationId),description:txt(v.description,600),hours:txt(v.hours,100),address:txt(v.address,160),phone:phone(v.phone),whatsapp:phone(v.whatsapp),photo:image(v.photo),visible:v.visible===true,items};}
export function createShop(fields,id=uid()){return normalizeShop({...fields,id,visible:false,items:[]});}
export function updateShop(s,fields){return normalizeShop({...s,...fields,id:s.id,items:s.items,visible:s.visible});}
export function setVisibility(s,visible){return normalizeShop({...s,visible:!!visible});}
export function upsertItem(s,fields,id=fields.id||uid()){const item=normalizeItem({...fields,id});if(!item)return null;const exists=s.items.some(x=>x.id===id);if(!exists&&s.items.length>=maxItems)return null;return normalizeShop({...s,items:exists?s.items.map(x=>x.id===id?item:x):[...s.items,item]});}
export function deleteItem(s,id){return normalizeShop({...s,items:s.items.filter(x=>x.id!==id)});}
function storageOf(s){return s===undefined?globalThis.localStorage:s;}
export function loadShop(storage){try{return normalizeShop(JSON.parse(storageOf(storage).getItem(BUSINESS_KEY)||"null"));}catch{return null;}}
export function saveShop(s,storage){const valid=normalizeShop(s);if(!valid)return false;try{storageOf(storage).setItem(BUSINESS_KEY,JSON.stringify(valid));return true;}catch{return false;}}
export function localShopFor(id,storage){if(LIVE_MODE)return null;const s=loadShop(storage);return s?.visible&&s.destinationId===id?s:null;}
export function readiness(s){return [{label:"Basic profile",done:!!s.name},{label:"Description",done:!!s.description},{label:"Shop photo",done:!!s.photo},{label:"Opening hours",done:!!s.hours},{label:"Public contact",done:!!(s.phone||s.whatsapp)},{label:"Catalogue",done:s.items.length>0}];}
export function descriptionDraft(s,language="en"){return language==="hi"?s.name+" — "+s.village+", "+s.district+" में स्थित स्थानीय व्यवसाय। हमारे उत्पादों और सेवाओं की जानकारी इस दुकान के पेज पर देखें। आने से पहले समय और उपलब्धता की पुष्टि करें।":s.name+" is a local business in "+s.village+", "+s.district+", Madhya Pradesh. Explore our products or services here and confirm timings and availability before visiting.";}
export function directoryMatches(b,q="",category="All"){const words=String(q).toLocaleLowerCase().trim().split(/\s+/).filter(Boolean),hay=[b.name,b.category,b.village,b.district,b.area,b.description,...(b.tags||[]),...(b.items||[]).map(x=>x.name)].join(" ").toLocaleLowerCase();return (category==="All"||b.category===category||directoryGroup(b.category)===category)&&words.every(w=>hay.includes(w));}
export const demoShop=normalizeShop({id:"demo-kalakund",name:"Railway Chai & Snacks",category:"Food & tea",village:"Kalakund",district:"Indore",destinationId:"kalakund",description:"A fictional example showing how a small tea stall could present its menu to travellers.",hours:"Example: 8 AM – 6 PM",address:"Example only; not an actual shop",visible:true,items:[{id:"demo-chai",name:"Masala chai",kind:"Product",price:"15",unit:"per cup",description:"Sample menu item"},{id:"demo-poha",name:"Poha",kind:"Product",price:"30",unit:"per plate",description:"Sample menu item"},{id:"demo-snack",name:"Local snack plate",kind:"Product",price:"50",unit:"per plate",description:"Sample menu item"}]});
