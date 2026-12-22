// Editorial travel-season recommendations. No live weather claim or external API call.
import {shuffled} from "./discovery-variety.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pair=(en,hi)=>({en,hi});
export const seasons={
 winter:{
  name:pair("Winter Special","सर्दियों की खास जगहें"),
  heading:pair("Sunlit days. Unhurried journeys.","सुनहरी धूप, सुकून भरी यात्राएँ।"),
  months:pair("October – March","अक्टूबर – मार्च"),
  intro:pair("Discover hill retreats, riverside towns and heritage trails in the cooler travel months.","ठंडे मौसम में पहाड़ी स्थलों, नदी किनारे बसे नगरों और ऐतिहासिक धरोहरों का आनंद लें।"),
  tip:pair("Pack layers for cool mornings and check visiting hours before setting out.","ठंडी सुबह के लिए गर्म कपड़े रखें और निकलने से पहले दर्शन व भ्रमण का समय जाँचें।"),
  source:"https://www.mptourism.com/kanha-orchha-Khajuraho-best-tourist-places-to-visit-in-madhya-pradesh.html",
  places:{
   pachmarhi:pair("Crisp hill air and scenic walks","ठंडी पहाड़ी हवा और खूबसूरत सैर"),
   khajuraho:pair("Comfortable temple and sculpture trails","मंदिरों और मूर्तिकला का आरामदायक भ्रमण"),
   maheshwar:pair("Narmada ghats and heritage walks","नर्मदा घाट और ऐतिहासिक गलियाँ"),
   orchha:pair("Palaces and riverside heritage","महल और नदी किनारे की धरोहर"),
   mandu:pair("Explore historic palaces in milder weather","सुहाने मौसम में ऐतिहासिक महल"),
   sanchi:pair("Open-air Buddhist heritage","खुले वातावरण में बौद्ध धरोहर"),
   bhimbetka:pair("Rock shelters and prehistoric art","शैलाश्रय और प्रागैतिहासिक कला"),
   "gwalior-fort":pair("Fort walks and architectural heritage","किले की सैर और वास्तुकला"),
   chanderi:pair("Heritage walks and handloom culture","ऐतिहासिक गलियाँ और हाथकरघा संस्कृति"),
   bhedaghat:pair("Marble landscapes and riverside views","संगमरमर की घाटी और नदी के दृश्य"),
   ujjain:pair("Temple visits in the cooler months","ठंडे मौसम में मंदिर दर्शन"),
   omkareshwar:pair("Pilgrimage and Narmada views","तीर्थ यात्रा और नर्मदा के दृश्य"),
   bandhavgarh:pair("Cool-season forest excursions","ठंडे मौसम में वन भ्रमण"),
   "pench-turia":pair("Forest outings and birdwatching","वन भ्रमण और पक्षी दर्शन"),
   "van-vihar":pair("Pleasant lakeside nature outings","झील किनारे प्रकृति की सैर")
  }
 },
 summer:{
  name:pair("Summer Special","गर्मियों की खास जगहें"),
  heading:pair("Find a little shade in the heart of India.","गर्मियों में खोजें सुकून की छाँव।"),
  months:pair("April – June","अप्रैल – जून"),
  intro:pair("Choose upland retreats or early-morning, permitted forest experiences away from the midday heat.","दोपहर की गर्मी से बचकर पहाड़ी स्थलों और सुबह के अनुमत वन भ्रमण का आनंद लें।"),
  tip:pair("Travel in cooler hours, carry water, and check heat alerts and safari permits. Wildlife sightings are not guaranteed.","ठंडे समय में यात्रा करें, पानी साथ रखें और गर्मी की चेतावनी व सफारी अनुमति जाँचें। वन्यजीव दिखने की गारंटी नहीं है।"),
  source:"https://www.mptourism.com/top-places-to-visit-in-madhya-pradesh-during-summers.html",
  places:{
   pachmarhi:pair("A relatively cooler Satpura hill retreat","सतपुड़ा की अपेक्षाकृत ठंडी पहाड़ियाँ"),
   tamia:pair("Shaded hills and forest panoramas","छायादार पहाड़ियाँ और वन दृश्य"),
   amarkantak:pair("Maikal uplands and peaceful retreats","मैकल की पहाड़ियाँ और शांत वातावरण"),
   "pench-turia":pair("Early-morning authorized safaris","सुबह की अधिकृत सफारी"),
   bandhavgarh:pair("Permitted forest drives in cooler hours","ठंडे समय में अनुमत वन भ्रमण"),
   kanha:pair("Early forest drives near seasonal water sources","सुबह के वन भ्रमण और जलस्रोत"),
   satpura:pair("Authorized forest experiences before midday heat","दोपहर की गर्मी से पहले अनुमत वन भ्रमण")
  }
 },
 monsoon:{
  name:pair("Monsoon Special","मानसून की खास जगहें"),
  heading:pair("When Madhya Pradesh turns green.","जब मध्य प्रदेश हरियाली ओढ़ लेता है।"),
  months:pair("July – September","जुलाई – सितंबर"),
  intro:pair("Rain-washed hills, emerald valleys and dramatic landscapes make this a season to explore carefully.","बारिश से धुली पहाड़ियाँ, हरी घाटियाँ और खूबसूरत प्राकृतिक दृश्य सावधानी से घूमने का मौका देते हैं।"),
  tip:pair("Check rain alerts and local closures. Stay at designated viewpoints, away from waterfall edges, rivers and flooded roads. Core safari zones may be closed.","बारिश और स्थानीय बंदिशों की जानकारी लें। तय दर्शनीय स्थलों पर रहें और झरनों के किनारे, नदियों व जलभराव वाली सड़कों से दूर रहें। मुख्य सफारी क्षेत्र बंद हो सकते हैं।"),
  source:"https://www.mptourism.com/top-5-monsoon-drives-through-madhya-pradesh.html",
  places:{
   mandu:pair("Rain-washed palaces and green valleys","बारिश में निखरे महल और हरी घाटियाँ"),
   tamia:pair("Mist and lush Satpura landscapes","धुंध और सतपुड़ा की हरियाली"),
   pachmarhi:pair("Green hills and seasonal scenery","हरी पहाड़ियाँ और मौसमी नज़ारे"),
   amarkantak:pair("Misty uplands and forest scenery","धुंध भरी पहाड़ियाँ और वन दृश्य"),
   patalpani:pair("Seasonal waterfall from permitted viewpoints only","केवल अनुमत स्थान से मौसमी जलप्रपात"),
   maheshwar:pair("Rain-washed fort and town heritage","बारिश में निखरी किले और नगर की धरोहर"),
   bhedaghat:pair("Marble scenery from safe, open visitor areas","सुरक्षित खुले दर्शनीय स्थानों से संगमरमर के दृश्य")
  }
 }
};
// These are travel-planning windows, not a meteorological forecast.
export function seasonAt(date=new Date()){
 const month=Number(new Intl.DateTimeFormat("en-US",{timeZone:"Asia/Kolkata",month:"numeric"}).format(date));
 return month>=7&&month<=9?"monsoon":month>=4&&month<=6?"summer":"winter";
}
export function seasonSelection(catalog,seed,{date=new Date(),offset=0,limit=4}={}){
 const key=seasonAt(date),season=seasons[key],known=season.places;
 const candidates=[...new Map(catalog.filter(p=>p&&Object.hasOwn(known,p.id)&&/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(p.id)).map(p=>[p.id,p])).values()];
 const shuffledList=shuffled(candidates,seed,"season-special:"+key);
 // Prefer district variety while retaining the visitor-local random order.
 const seen=new Set(),first=[],rest=[];
 for(const p of shuffledList){const district=p.district||p.id;(seen.has(district)?rest:first).push(p);seen.add(district);}
 const order=first.concat(rest),count=order.length,size=Math.max(1,Math.min(8,Math.floor(limit)||4));
 const start=count?((Math.floor(offset)||0)%count+count)%count:0;
 const rows=order.slice(start).concat(order.slice(0,start)).slice(0,size).map(place=>({place,reason:known[place.id]}));
 return {key,season,rows,total:count,offset:start,nextOffset:count?(start+size)%count:0};
}
const motif={
 winter:'<path d="M32 5v54M8.6 18.5l46.8 27M8.6 45.5l46.8-27M24 12l8 8 8-8M24 52l8-8 8 8M11 28l11-3-3-11M45 50l-3-11 11-3M11 36l11 3-3 11M45 14l-3 11 11 3"/>',
 summer:'<circle cx="32" cy="32" r="13"/><path d="M32 3v12m0 34v12M3 32h12m34 0h12M11 11l9 9m24 24 9 9M11 53l9-9m24-24 9-9"/>',
 monsoon:'<path d="M15 32a12 12 0 0 1 1-24 17 17 0 0 1 31 7 9 9 0 0 1-1 18H15M18 41l-5 9m18-9-5 9m18-9-5 9m12-9-5 9"/>'
};
const text=(value,hi)=>hi?value.hi:value.en;
export function renderSeasonSpecial(view,{lang="en",saved=new Set(),photo,credit,icon}={}){
 if(!view.rows.length)return "";
 const hi=lang==="hi",l=(en,hindi)=>hi?hindi:en,s=view.season,txt=v=>E(text(v,hi));
 const cards=view.rows.map(({place:p,reason})=>{
  const name=hi?p.hi||p.name:p.name_en||p.name,href="#place/"+E(p.id),on=saved.has(p.id);
  return '<article class="mp-season-card" data-season-place="'+E(p.id)+'"><div class="mp-season-media"><a href="'+href+'" aria-label="'+E(l("Explore ","घूमने जाएँ ")+name)+'">'+photo(p)+'</a><button type="button" class="d-heart '+(on?"is-saved":"")+'" data-save="'+E(p.id)+'" aria-pressed="'+on+'" aria-label="'+E(l(on?"Remove ":"Save ",on?"हटाएँ ":"सहेजें ")+name)+'">'+icon("heart")+'</button></div><div class="mp-season-body"><p class="mp-season-district">'+icon("pin")+' '+E(p.district)+'</p><h3><a href="'+href+'">'+E(name)+'</a></h3><p class="mp-season-reason">'+txt(reason)+'</p><a class="mp-season-link" href="'+href+'">'+l("Explore destination","जगह देखें")+' '+icon("arrow")+'</a></div><details class="mp-season-credit"><summary>'+l("Photo credit","फोटो श्रेय")+'</summary>'+credit(p)+'</details></article>';
 }).join("");
 return '<section id="season-special" class="d-section mp-season mp-season-'+view.key+'" data-season="'+view.key+'" aria-labelledby="mp-season-heading"><div class="mp-season-head"><div><p class="mp-season-eyebrow"><span aria-hidden="true">✦</span> '+l("SEASON SPECIAL","मौसम विशेष")+'</p><h2 id="mp-season-heading">'+txt(s.name)+'</h2><p class="mp-season-tagline">'+txt(s.heading)+'</p><p class="mp-season-intro">'+txt(s.intro)+'</p></div><div class="mp-season-calendar"><svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+motif[view.key]+'</svg><span>'+l("CURRENT TRAVEL SEASON","वर्तमान यात्रा मौसम")+'</span><strong>'+txt(s.months)+'</strong></div></div><div class="mp-season-grid">'+cards+'</div><div class="mp-season-bottom"><p class="mp-season-tip"><strong>'+l("Season tip:","मौसमी सुझाव:")+'</strong> '+txt(s.tip)+'</p><div class="mp-season-actions">'+(view.total>view.rows.length?'<button type="button" class="mp-season-more" data-season-more="'+view.nextOffset+'">'+l("More seasonal picks","और मौसमी जगहें")+' '+icon("arrow")+'</button>':"")+'<a class="mp-season-source" href="'+E(s.source)+'" target="_blank" rel="noopener noreferrer">'+l("MP Tourism seasonal guidance ↗","मध्य प्रदेश पर्यटन मार्गदर्शन ↗")+'</a></div></div><p class="mp-season-note">'+l("Seasonal suggestions, not live weather or access updates.","मौसमी सुझाव हैं, वर्तमान मौसम या प्रवेश की लाइव जानकारी नहीं।")+'</p></section>';
}
