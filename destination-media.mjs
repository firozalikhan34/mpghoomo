import {liveCatalog,recordsOf,sourcePhoto} from "./catalog-state.mjs";
// Photo identity, source and license are kept together. Regional and historical photos are explicitly labeled.
const commons=(id,title,where,path,credit,license="by-sa/4.0",note="",small=false)=>{
 const base="https://upload.wikimedia.org/wikipedia/commons/",file=path.split("/").pop();
 return {id,title,where,url:small?base+path:base+"thumb/"+path+"/960px-"+file,thumb:small?base+path:base+"thumb/"+path+"/330px-"+file,fallback:base+path,source:"https://commons.wikimedia.org/wiki/File:"+file,credit,license:"CC "+license.toUpperCase().replace("/"," "),licenseUrl:"https://creativecommons.org/licenses/"+license+"/",note,kind:"photo"};
};
const aerial=commons("patalpani-aerial","Waterfall, tracks & valley","Patalpani · nearby","c/c5/PATALPANI_WATERFALL_INDORE_WALLPAPER.jpg","Nagarnigga","by-sa/4.0","Aerial view, 2023.");
const falls=commons("patalpani-falls","The monsoon cascade","Patalpani · nearby","2/28/Patalpani_Waterfalls.jpg","Anvesh Sharma","by-sa/4.0","Photographed in August 2016; not live conditions.");
const choral=commons("choral-river","Quiet waters of Choral","Choral Dam · nearby","d/d2/River_choral.jpg","Gajendra");
const dusk=commons("choral-dusk","Evening by the reservoir","Choral Dam · nearby","e/ec/A_view_at_dusk_Choral_Dam%2C_Mhow%2C_Indore_Madhya_Pradesh_India_2014.jpg","Kirandeep Atwal","by-sa/2.0","Photographed in 2014.");
const hills=commons("choral-hills","Green roads towards Choral","Mhow–Choral region","8/86/Ghats_near_Mhow%2C_Indore.JPG","Abhishek727","by-sa/3.0");
const archive=commons("kalakund-archive","A railway story from 1916","Kalakund–Mhow · archive","6/6e/VIADUCT_NEAR_KALAKUND_AND_MHOW_%28130_FEET_HIGH%29.jpg","Raphael Tuck & Sons","by/4.0","Historical postcard, not a present-day photograph.",true);
const sweet=commons("kalakand-example","Kalakand, the milk sweet","Food example · not a Kalakund shop","9/9a/Kalakand_-_Our_home_at_Pune_-_Maharashtra_-IMG_20200824_184539.jpg","Milind Bhadvankar","by-sa/4.0","Photographed in Pune; representative food photo only.");
const art=(id,title,type)=>({id,title,where:"Illustrated attraction preview",kind:"illustration",art:type,credit:"MPGhoomo",note:"Original illustration, not an actual photograph"});
function cover(p){const f=p.photo;return {id:p.id+"-cover",title:p.id==="kalakund"?"Through the train window":p.name,where:p.name+(f.license?" · destination photo":" · creator video thumbnail"),url:f.url,thumb:f.url,source:f.source,credit:f.credit,kind:f.license?"photo":"video thumbnail",license:f.license?"CC BY-SA "+f.license:null,licenseUrl:f.license?"https://creativecommons.org/licenses/by-sa/"+f.license+"/":null,note:f.license?"Catalog photograph.":"Creator video preview; see the original video."};}
export function visualCatalog(p){
 if(liveCatalog){const visual=(id,d)=>{const f=sourcePhoto(d);const m=(d.license||"").match(/^CC BY-SA ([\d.]+)$/);return {id,title:d.title,where:d.location||p.name,url:d.image?f.url:null,thumb:d.image?f.url:null,source:f.source,credit:f.credit,kind:d.image?"photo":"illustration",art:"heritage",license:d.license||"",licenseUrl:f.licenseUrl||(m?"https://creativecommons.org/licenses/by-sa/"+m[1]+"/":null),note:d.photo_note||d.description||(!d.image?"Illustration, no published photograph":"Published image")};};const rows=recordsOf("gallery",p.id).map(x=>visual(x.id,x.data));const first=visual(p.id+"-cover",{title:p.photo.caption||p.name,image:p.photo.illustration?"":p.photo.url,source:p.photo.source,photo_license_url:p.photo.licenseUrl,photo_note:p.photo.note,credit:p.photo.credit,license:p.photo.rights});const gallery=[first,...rows.filter(x=>x.url!==first.url)];const stops=p.stops.map((x,i)=>x.media?.image?visual(x.id,x.media):art(p.id+"-stop-"+i,x.title,"heritage"));return {gallery,stops,lightbox:[...gallery,...stops.filter(x=>x.url)]};}

 let gallery=[cover(p)],stops=p.stops.map((s,i)=>art(p.id+"-stop-"+i,s.title,/food|craft|weav/i.test(s.kind+" "+s.title)?"food":/rail/i.test(s.kind)?"rail":/river|water|lake|nature|hill|landscape/i.test(s.kind)?"nature":"heritage"));
 if(p.id==="kalakund"){gallery=[aerial,cover(p),falls,choral,dusk,hills,archive];stops=[art("kalakund-station","Kalakund railway station","rail"),aerial,sweet];}
 if(p.id==="patalpani"){gallery=[aerial,falls,cover(p)];stops=[falls,aerial,archive];}
 if(p.id==="choral"){gallery=[choral,dusk,hills];stops=[choral,hills,art("choral-village","Village surroundings","village")];}
 const seen=new Set();gallery=gallery.filter(f=>f.url&&!seen.has(f.url)&&seen.add(f.url));
 return {gallery,stops,lightbox:gallery.concat(stops.filter(f=>f.url&&!gallery.some(x=>x.id===f.id)))};
}
export function wrapIndex(i,n){return n>0?((Math.trunc(Number(i)||0)%n)+n)%n:0;}
export function swipeDirection(dx,dy){return Math.abs(dx)>=45&&Math.abs(dx)>Math.abs(dy)*1.25?(dx<0?1:-1):0;}
