import test from "node:test";
import assert from "node:assert/strict";
import {liveRoute,LIVE_MODE} from "../live-mode.mjs";
import {request,online} from "../live/client.mjs";
test("preview stays unchanged and server redirects only account routes",()=>{assert.equal(LIVE_MODE,false);assert.equal(liveRoute("#register"),"register/creator");assert.equal(liveRoute("#business?place=kalakund"),"register/business");assert.equal(liveRoute("#traveler"),"register/traveler");assert.equal(liveRoute("#home"),"");assert.equal(liveRoute("#place/kalakund"),"");});
test("same origin API and fail closed",async()=>{const original=globalThis.fetch;try{globalThis.fetch=async (url,opts)=>{assert.equal(url,"/api/v1/health");assert.equal(opts.credentials,"same-origin");assert.equal(opts.redirect,"error");return {ok:true,json:async()=>({status:"ok",version:"10.0"})};};assert.equal(await online(),true);globalThis.fetch=async()=>({ok:false,status:404,json:async()=>({detail:"Not found"})});assert.equal(await online(),false);await assert.rejects(()=>request("/health"),/Not found/);}finally{globalThis.fetch=original;}});
