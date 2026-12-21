import test from "node:test";
import assert from "node:assert/strict";
import {homepageSelection,shuffled} from "../discovery-variety.mjs";
const catalog=Array.from({length:66},(_,i)=>({id:"place-"+i,district:"district-"+i%22,kind:i<24?"Heritage":i<44?"Nature":"Spiritual",hidden:i%5===0,top:i<4}));
const ids=list=>list.map(p=>p.id);
const initial=s=>[s.hero[0],s.postcard,...s.hidden,...s.history,...s.top,...s.exploreOrder.slice(0,8),...s.hero.slice(1)].filter(Boolean);
test("different visits rotate destinations, same visit stays stable and published catalog is not mutated",()=>{
 const before=JSON.stringify(catalog),a=homepageSelection(catalog,123),b=homepageSelection(catalog,456);
 assert.deepEqual(a,homepageSelection(catalog,123));
 assert.notDeepEqual(ids(a.exploreOrder.slice(0,8)),ids(b.exploreOrder.slice(0,8)));
 assert.ok(new Set(Array.from({length:100},(_,seed)=>homepageSelection(catalog,seed).hero[0].id)).size>20);
 assert.equal(JSON.stringify(catalog),before);
});
test("large catalog avoids duplicate placements and retains real categories",()=>{
 for(let seed=0;seed<30;seed++){
  const s=homepageSelection(catalog,seed);
  assert.equal(s.hero.length,8);assert.equal(s.top.length,4);assert.equal(s.hidden.length,3);assert.equal(s.history.length,5);
  assert.equal(new Set(ids(initial(s))).size,initial(s).length);
  assert.ok(s.hidden.every(p=>p.hidden||p.kind==="Hidden gems"));
  assert.ok(s.history.every(p=>p.kind==="Heritage"));
  assert.equal(new Set(s.exploreOrder.slice(0,8).map(p=>p.district)).size,8);
  assert.equal(new Set(ids(s.exploreOrder)).size,catalog.length);
  assert.deepEqual([...ids(s.exploreOrder)].sort(),[...ids(catalog)].sort());
 }
});
test("reload avoids immediate repeated opening even with the same seed and editorial suggestions never pin a destination",()=>{
 const a=homepageSelection(catalog,42,{heroSuggestions:["place-0"]});
 const b=homepageSelection(catalog,42,{previousHero:a.hero[0].id,heroSuggestions:["place-0"]});
 assert.notEqual(a.hero[0].id,b.hero[0].id);
 assert.ok(Array.from({length:50},(_,seed)=>homepageSelection(catalog,seed,{heroSuggestions:["place-0"]}).hero[0].id).some(id=>id!=="place-0"));
});
test("empty and tiny catalogs degrade gracefully without duplicates within a shelf",()=>{
 const empty=homepageSelection([],1);assert.deepEqual(empty.hero,[]);assert.equal(empty.postcard,undefined);
 for(const count of [1,2,4,10]){
  const s=homepageSelection(catalog.slice(0,count),7,{previousHero:"place-0"});
  assert.equal(s.hero.length,Math.min(8,count));assert.equal(s.exploreOrder.length,count);
  for(const list of [s.hero,s.top,s.hidden,s.history,s.exploreOrder])assert.equal(new Set(ids(list)).size,list.length);
  if(count>1)assert.notEqual(s.hero[0].id,"place-0");
 }
});
test("shuffled page is a stable permutation",()=>{
 const a=shuffled(catalog,1,"page");assert.deepEqual(a,shuffled(catalog,1,"page"));assert.notDeepEqual(a,shuffled(catalog,2,"page"));assert.deepEqual(ids(a).sort(),ids(catalog).sort());
});
