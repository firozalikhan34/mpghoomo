// Visitor-local, non-tracking destination variety. No network request or global catalog mutation.
export function visitSeed(){
 try{return globalThis.crypto.getRandomValues(new Uint32Array(1))[0];}catch{return Math.floor(Math.random()*4294967296);}
}
function hash(value){
 let h=2166136261;for(const c of String(value)){h^=c.charCodeAt(0);h=Math.imul(h,16777619);}return h>>>0;
}
function random(seed,salt){
 let a=hash(String(seed)+":"+salt);return ()=>{a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296;};
}
export function shuffled(items,seed,salt="catalog",preferred=[]){
 const list=[...items],rng=random(seed,salt),boost=new Set(preferred);
 if(boost.size){
  // Editorial suggestions receive a modest chance boost, never a pinned position.
  return list.map(item=>({item,key:-Math.log(Math.max(rng(),1e-12))/(boost.has(item.id)?2:1)})).sort((a,b)=>a.key-b.key).map(x=>x.item);
 }
 for(let i=list.length-1;i>0;i--){const j=Math.floor(rng()*(i+1));[list[i],list[j]]=[list[j],list[i]];}return list;
}
function districtFirst(items){
 const seen=new Set(),first=[],rest=[];
 for(const p of items){const d=p.district||p.id;if(seen.has(d))rest.push(p);else{seen.add(d);first.push(p);}}
 return first.concat(rest);
}
export function homepageSelection(catalog,seed,{previousHero="",heroSuggestions=[]}={}){
 const pool=[...new Map(catalog.map(p=>[p.id,p])).values()],used=new Set();
 const take=(candidates,n,salt,preferred=[])=>{
  const order=shuffled(candidates,seed,salt,preferred);
  const fresh=districtFirst(order.filter(p=>!used.has(p.id))),reused=districtFirst(order.filter(p=>used.has(p.id)));
  const picks=fresh.concat(reused).slice(0,n);picks.forEach(p=>used.add(p.id));return picks;
 };
 // Always choose a different opening hero on a same-tab reload when alternatives exist.
 const openingPool=pool.length>1?pool.filter(p=>p.id!==previousHero):pool;
 const opening=take(openingPool,1,"hero-opening",heroSuggestions);
 const postcard=take(pool.filter(p=>p.id!==opening[0]?.id),1,"postcard")[0]||opening[0];
 // Reserve category-specific picks before the unrestricted shelves.
 const hidden=take(pool.filter(p=>p.hidden||p.kind==="Hidden gems"),3,"hidden");
 const history=take(pool.filter(p=>p.kind==="Heritage"),5,"heritage");
 const top=take(pool,4,"more-places");
 const first=take(pool,8,"explore");
 const firstIds=new Set(first.map(p=>p.id));
 const exploreOrder=first.concat(shuffled(pool.filter(p=>!firstIds.has(p.id)),seed,"explore-rest"));
 const hero=opening.concat(take(pool.filter(p=>p.id!==opening[0]?.id),7,"hero-slides",heroSuggestions));
 return {hero,postcard,top,hidden,history,exploreOrder,order:shuffled(pool,seed,"mood-order")};
}
