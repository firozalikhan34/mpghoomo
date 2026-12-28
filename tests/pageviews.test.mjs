import test from "node:test";
import assert from "node:assert/strict";
import {explorerViewKey,liveViewKey} from "../pageviews.mjs";
test("home section anchors and query changes are not separate page views",()=>{
 assert.equal(explorerViewKey("#home",true),explorerViewKey("#nearby",true));
 assert.equal(explorerViewKey("#place/laxmani?tab=photos"),explorerViewKey("#place/laxmani"));
 assert.notEqual(explorerViewKey("#place/laxmani"),explorerViewKey("#place/mandu"));
});
test("public routes count and private account routes do not",()=>{
 for(const route of ["#browse","#browse/businesses/100","#destination/mandu","#listing/businesses/shop","#reviews/mandu","#submit-entry"])assert.ok(liveViewKey(route),route);
 for(const route of ["#admin","#workspace","#orders","#edit/new/businesses","#onboarding/abc","#login","#register/business"])assert.equal(liveViewKey(route),null,route);
});
