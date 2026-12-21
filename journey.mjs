import {liveCatalog} from "./catalog-state.mjs";
import {places,distanceKm} from "./places.mjs";
export const moods=[
{id:"slow",hi:"सुकून",name:"Slow down",symbol:"wave",caption:"Rivers & peaceful valleys",ids:["maheshwar","choral","kalakund","orchha"]},
{id:"wild",hi:"प्रकृति",name:"Into the wild",symbol:"mountain",caption:"Hills, forests & falls",ids:["patalpani","pachmarhi","bhedaghat","choral","kalakund"]},
{id:"past",hi:"विरासत",name:"Time travel",symbol:"arch",caption:"Palaces & ancient stories",ids:["mandu","bhimbetka","sanchi","orchha","khajuraho","maheshwar"]},
{id:"sacred",hi:"आस्था",name:"Soulful trails",symbol:"sun",caption:"Sacred places & traditions",ids:["ujjain","sanchi","maheshwar","khajuraho"]}
];
export function moodPicks(id,origin=null,offset=0){const mood=moods.find(m=>m.id===id)||moods[0];let list=liveCatalog?places.filter(p=>mood.ids.includes(p.id)||({slow:p.hidden||p.kind==="Nature",wild:p.kind==="Nature"||p.hidden,past:p.kind==="Heritage",sacred:p.kind==="Spiritual"})[mood.id]):mood.ids.map(id=>places.find(p=>p.id===id)).filter(Boolean);if(Array.isArray(origin)&&origin.length===2&&origin.every(Number.isFinite))list=list.map(p=>({...p,distance:distanceKm(origin[0],origin[1],p)})).sort((a,b)=>a.distance-b.distance);if(list.length&&offset){const n=((offset%list.length)+list.length)%list.length;list=list.slice(n).concat(list.slice(0,n));}return list.slice(0,3);}
export function collections(){if(liveCatalog)return {top:places.filter(p=>p.top).slice(0,4),hidden:places.filter(p=>p.hidden||p.kind==="Hidden gems").slice(0,3),history:places.filter(p=>p.kind==="Heritage").slice(0,5)};const select=ids=>ids.map(id=>places.find(p=>p.id===id)).filter(Boolean);return {top:select(["bhedaghat","pachmarhi","ujjain","khajuraho"]),hidden:select(["kalakund","choral","patalpani"]),history:select(["mandu","orchha","sanchi","bhimbetka","maheshwar"])};}
