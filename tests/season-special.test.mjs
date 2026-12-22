import test from "node:test";
import assert from "node:assert/strict";
import {seasonAt,seasons,seasonSelection,renderSeasonSpecial} from "../season-special.mjs";
const catalog=[...new Set(Object.values(seasons).flatMap(s=>Object.keys(s.places)))].map((id,i)=>({id,name:id,name_en:id,hi:"स्थल "+i,district:"district-"+i,photo:{url:"example"}}));
const date=s=>new Date(s+"T12:00:00+05:30");
test("travel season boundaries follow Indian time and repeat every year",()=>{
 for(const [month,expected] of [[1,"winter"],[2,"winter"],[3,"winter"],[4,"summer"],[5,"summer"],[6,"summer"],[7,"monsoon"],[8,"monsoon"],[9,"monsoon"],[10,"winter"],[11,"winter"],[12,"winter"]]){
  assert.equal(seasonAt(date("2026-"+String(month).padStart(2,"0")+"-15")),expected);
 }
 assert.equal(seasonAt(new Date("2026-03-31T18:29:59Z")),"winter");
 assert.equal(seasonAt(new Date("2026-03-31T18:30:00Z")),"summer");
 assert.equal(seasonAt(new Date("2027-06-30T18:30:00Z")),"monsoon");
 assert.equal(seasonAt(new Date("2027-09-30T18:30:00Z")),"winter");
});
test("seasonal recommendations only use the current published catalog, with variety and no duplicates",()=>{
 const before=JSON.stringify(catalog),d=date("2026-12-22"),a=seasonSelection(catalog,42,{date:d});
 assert.equal(a.key,"winter");assert.equal(a.rows.length,4);
 assert.deepEqual(a,seasonSelection(catalog,42,{date:d}));
 assert.ok(new Set(Array.from({length:30},(_,i)=>seasonSelection(catalog,i,{date:d}).rows[0].place.id)).size>5);
 const b=seasonSelection(catalog,42,{date:d,offset:a.nextOffset});
 assert.ok(b.rows.every(x=>!a.rows.some(y=>y.place.id===x.place.id)));
 for(const [day,key] of [["2026-05-15","summer"],["2026-08-15","monsoon"]]){
  const view=seasonSelection(catalog,42,{date:date(day)});
  assert.equal(view.key,key);assert.ok(view.rows.every(x=>Object.hasOwn(seasons[key].places,x.place.id)));
 }
 const partial=[{id:"maheshwar",name:"Maheshwar",district:"Khargone"},{id:"unpublished",name:"Unknown"},{id:"maheshwar",name:"Maheshwar",district:"Khargone"}];
 assert.deepEqual(seasonSelection(partial,1,{date:d}).rows.map(x=>x.place.id),["maheshwar"]);
 assert.equal(seasonSelection([],1,{date:d}).total,0);assert.equal(JSON.stringify(catalog),before);
});
test("season UI contains real destination links, matching theme, translated reason and conditional rotation",()=>{
 const d=date("2026-12-22"),options={photo:()=>"<img>",credit:()=>"<a>Source</a>",icon:()=>"<svg></svg>"};
 const rows=catalog.filter(p=>["pachmarhi","khajuraho","maheshwar"].includes(p.id));
 const view=seasonSelection(rows,42,{date:d});
 const html=renderSeasonSpecial(view,options);
 assert.match(html,/id="season-special"/);assert.match(html,/Winter <em>Special<\/em>/);assert.match(html,/class="mp-heading mp-season-head"/);assert.match(html,/class="d-grid mp-season-grid"/);assert.match(html,/class="d-card mp-season-card"/);assert.match(html,/class="d-card-body"/);assert.match(html,/mp-season-winter/);
 for(const p of rows)assert.ok(html.includes('href="#place/'+p.id+'"'));
 assert.doesNotMatch(html,/data-season-more/);
 assert.match(renderSeasonSpecial(view,{...options,lang:"hi"}),/सर्दियों की खास जगहें/);
 assert.match(renderSeasonSpecial(seasonSelection(catalog,42,{date:d}),options),/data-season-more/);
 assert.equal(renderSeasonSpecial(seasonSelection([],42,{date:d}),options),"");
});
