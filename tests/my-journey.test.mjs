import test from "node:test";
import assert from "node:assert/strict";
import {renderMyJourney} from "../my-journey.mjs";
const renderCard=p=>'<article data-card="'+p.id+'"></article>';
const mandu={id:"mandu",district:"Dhar"},bagh={id:"bagh",district:"Dhar"},kanha={id:"kanha",district:"Mandla"};
test("empty journey has both useful empty states and working routes",()=>{
 const html=renderMyJourney({renderCard});
 assert.match(html,/mpj-empty-pair/);
 assert.match(html,/data-journey-empty="saved"/);
 assert.match(html,/data-journey-empty="visited"/);
 for(const name of ["heart","pin","map"])assert.ok(html.includes('data-journey-count="'+name+'">0</strong>'));
 for(const href of ["#explore","#passport","#ai"])assert.ok(html.includes('href="'+href+'"'));
 assert.match(html,/No account needed/);
});
test("populated collections use existing card renderer and real unique district totals",()=>{
 const html=renderMyJourney({saved:[mandu,kanha],visited:[mandu,bagh,kanha],synced:true,renderCard});
 assert.ok(html.includes('data-journey-count="heart">2</strong>'));
 assert.ok(html.includes('data-journey-count="pin">3</strong>'));
 assert.ok(html.includes('data-journey-count="map">2</strong>'));
 assert.equal((html.match(/data-card=/g)||[]).length,5);
 assert.doesNotMatch(html,/data-journey-empty=/);
 assert.match(html,/synced to your account/);
});
test("only the empty collection receives an empty state",()=>{
 const html=renderMyJourney({saved:[mandu],visited:[],renderCard});
 assert.doesNotMatch(html,/mpj-empty-pair|data-journey-empty="saved"/);
 assert.match(html,/data-journey-empty="visited"/);
});
