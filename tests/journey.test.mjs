import test from "node:test";
import assert from "node:assert/strict";
import {moods,moodPicks,collections} from "../journey.mjs";
test("moods each return three valid distinct destinations",()=>{for(const m of moods){const p=moodPicks(m.id);assert.equal(p.length,3);assert.equal(new Set(p.map(x=>x.id)).size,3);assert.ok(p.every(x=>m.ids.includes(x.id)));}});
test("location sorts by actual approximate distance",()=>{const p=moodPicks("wild",[22.72,75.86]);assert.ok(p.every((x,i)=>Number.isFinite(x.distance)&&(!i||x.distance>=p[i-1].distance)));});
test("surprise rotates catalog",()=>assert.notEqual(moodPicks("past",null,0)[0].id,moodPicks("past",null,1)[0].id));
test("editorial collections do not repeat places",()=>{const ids=Object.values(collections()).flat().map(p=>p.id);assert.equal(ids.length,12);assert.equal(new Set(ids).size,12);});
