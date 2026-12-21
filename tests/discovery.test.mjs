import test from "node:test";
import assert from "node:assert/strict";
import {places,searchPlaces,nearest,isPublicRoute} from "../places.mjs";
test("public homepage never requires login",()=>{for(const hash of ["","#home","#nearby","#place/kalakund","#business","#traveler","#saved"])assert.equal(isPublicRoute(hash),true);for(const hash of ["#register","#login","#dashboard","#profile"])assert.equal(isPublicRoute(hash),false)});
test("search works for micro-destinations, Hindi and categories",()=>{assert.equal(searchPlaces("kalakund")[0].id,"kalakund");assert.equal(searchPlaces("महेश्वर")[0].id,"maheshwar");assert.ok(searchPlaces("waterfall").some(p=>p.id==="patalpani"));assert.ok(searchPlaces("","Hidden gems").every(p=>p.hidden||p.kind==="Hidden gems"));assert.equal(searchPlaces("no-such-place").length,0)});
test("nearby sorting returns real finite approximate distances",()=>{let r=nearest(22.7196,75.8577);assert.equal(r.length,5);assert.ok(r.every(p=>Number.isFinite(p.distance)));assert.ok(r.every((p,i)=>i===0||p.distance>=r[i-1].distance));assert.ok(r.slice(0,3).some(p=>p.id==="patalpani"));});
test("unique place ids and source metadata",()=>{assert.equal(new Set(places.map(p=>p.id)).size,places.length);assert.ok(places.every(p=>p.photo.source&&p.photo.credit&&p.things.length));});
