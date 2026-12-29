import test from "node:test";
import assert from "node:assert/strict";
import {places} from "../places.mjs";
import {getExperience} from "../destination-data.mjs";
import {visualCatalog,wrapIndex,swipeDirection} from "../destination-media.mjs";
import {renderDestination} from "../destination.mjs";
test("Kalakund gallery has seven unique attributed views",()=>{const m=visualCatalog(getExperience("kalakund"));assert.equal(m.gallery.length,7);assert.equal(new Set(m.gallery.map(f=>f.url)).size,7);assert.ok(m.gallery.every(f=>f.source&&f.credit&&f.where));assert.equal(m.stops[0].kind,"illustration");assert.match(m.stops[2].where,/not a Kalakund shop/);});
test("all destinations render visual attraction cards",()=>{for(const p of places){const d=getExperience(p.id),v=visualCatalog(d),h=renderDestination(d);assert.ok(v.gallery.length);assert.equal(v.stops.length,d.stops.length);assert.ok(h.includes('id="v41-lightbox"')&&h.includes('id="v4-gallery"')&&h.includes('data-save="'+p.id+'"'));}});
test("slideshow wraps and swipe ignores vertical scroll",()=>{assert.equal(wrapIndex(-1,7),6);assert.equal(wrapIndex(7,7),0);assert.equal(wrapIndex(2,0),0);assert.equal(swipeDirection(-70,8),1);assert.equal(swipeDirection(70,8),-1);assert.equal(swipeDirection(25,1),0);assert.equal(swipeDirection(70,100),0);});
test("Kalakund controls, businesses and passport remain",()=>{const h=renderDestination(getExperience("kalakund"));for(const s of ['data-v41-autoplay','data-v41-thumb="6"','data-v41-light-step','data-v4-stop="2"','data-video="9liSzBTMluo"','Illustration · actual photo awaited'])assert.ok(h.includes(s),s);assert.equal((h.match(/class="v41-stop-image/g)||[]).length,3);});

test("destination photographs retain metadata without repeating credits in cards",()=>{
 const p=getExperience("kalakund"),html=renderDestination(p);
 assert.doesNotMatch(html,/class="(?:v4-credit|v41-credit|v41-stop-credit)"/);
 assert.ok(visualCatalog(p).gallery.every(f=>f.credit&&f.source));
});
