// Pure, client-only nearby ranking; no coordinate upload or IP geolocation.
import {distanceKm} from "./places.mjs";
export const maxAccuracy=5000;
export const NEAR_RADIUS=100;
export function rankNearby(places,origin,{radius=NEAR_RADIUS,limit=12}={}){
 if(!Array.isArray(origin)||origin.length!==2||!origin.every(Number.isFinite))return [];
 return places.filter(p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon)).map(p=>({...p,distance:distanceKm(origin[0],origin[1],p)})).filter(p=>p.distance<=radius).sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id)).slice(0,limit);
}
export function validLocation(coords){
 return !!coords&&Number.isFinite(coords.latitude)&&Number.isFinite(coords.longitude)&&Math.abs(coords.latitude)<=90&&Math.abs(coords.longitude)<=180&&Number.isFinite(coords.accuracy)&&coords.accuracy>=0&&coords.accuracy<=maxAccuracy;
}
export function locationLabel(origin,cities){
 if(!origin)return "";
 const near=Object.entries(cities).filter(([,p])=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)).map(([name,p])=>({name,distance:distanceKm(origin[0],origin[1],{lat:p[0],lon:p[1]})})).sort((a,b)=>a.distance-b.distance)[0];
 return near&&near.distance<=25?near.name:"";
}
