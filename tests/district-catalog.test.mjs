import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {project} from "../catalog-state.mjs";
import {rankNearby,validLocation,locationLabel} from "../nearby.mjs";
import {cities} from "../places.mjs";
const raw=JSON.parse(readFileSync(new URL("../backend/district_catalog.json",import.meta.url),"utf8"));
const starter=JSON.parse(readFileSync(new URL("../backend/starter.json",import.meta.url),"utf8"));
const records=[...starter.records.destinations,...raw.records.destinations].map(({id,...data})=>({id,kind:"destinations",data}));
test("54 additive entries cover all 55 districts with old catalog",()=>{
 assert.equal(raw.records.destinations.length,54);assert.equal(raw.records.attractions.length,89);assert.equal(raw.records.knowledge.length,54);
 assert.equal(new Set(records.map(r=>r.id)).size,66);assert.deepEqual([...new Set(records.map(r=>r.data.district))].sort(),[...raw.districts].sort());
 for(const r of raw.records.destinations){assert.match(r.coordinate_source,/^https:\/\//);assert.ok(r.visit_tip&&r.description_hi&&r.description);assert.equal(r.image,undefined);}
});
test("Sirali ranks local Harda attractions before distant cities",()=>{
 const {destinations}=project({records,settings:{}});
 const found=rankNearby(destinations,cities.Sirali);
 assert.equal(found[0].id,"sirali-local");assert.ok(found[1].distance<12);assert.equal(found[1].id,"makdai");
 for(const id of ["charuwa","harda-town","handia","nemawar","hanuwantiya"])assert.ok(found.some(p=>p.id===id),id);
 assert.ok(found.every(p=>p.distance<=100));
 assert.ok(!found.some(p=>p.id==="patalpani"));
 assert.equal(locationLabel(cities.Sirali,cities),"Sirali");
});
test("poor accuracy is not accepted as precise and radius never fabricates results",()=>{
 assert.equal(validLocation({latitude:22.15,longitude:77.06,accuracy:30}),true);
 assert.equal(validLocation({latitude:22.15,longitude:77.06,accuracy:20000}),false);
 assert.equal(validLocation({latitude:91,longitude:77,accuracy:5}),false);
 const {destinations}=project({records,settings:{}});assert.deepEqual(rankNearby(destinations,[0,0]),[]);
});
