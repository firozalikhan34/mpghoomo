import test from "node:test";
import assert from "node:assert/strict";
import {businessTypes,groupFor,offerUnits} from "../business-types.mjs";
import {businessDashboard,businessRegistration,offerEditor} from "../live/business-ui.mjs";
import {businessListingForm} from "../live/business-listing.mjs";
import {publicBusinessProfile,publicBusinessKinds,listingImages} from "../live/public-business.mjs";
const mid="a".repeat(32),dest={id:"mandu",data:{title:"Mandu",district:"Dhar"}};
const user={name:"Local owner",phone_verified:false,business_phone_required:false};
for(const category of businessTypes){
 test(category+" has coherent signup, editor, dashboard and public profile",()=>{
  const g=groupFor(category),c=publicBusinessKinds[g.id],d={title:"Business <test>",category,district:"Dhar",location:"Market road",destinationId:dest.id,public_contact:"+919876543210",mediaId:mid,description:"Local details",offers:[{id:"item",name:"Example item",price:"1250",unit:g.unit,quantity:2,capacity:4,available:true,bookable:false}]},r={id:"business",kind:"businesses",status:"approved",published:true,booking_enabled:false,inquiry_enabled:true,data:d};
  assert.ok(businessRegistration([dest],"mandu",{required:false,configured:false}).includes('value="'+category+'"'));
  assert.ok(businessListingForm(r,[dest]).includes('value="'+category+'" selected'));
  assert.match(businessDashboard(user,[r]),/View live listing/);
  const editor=offerEditor(r,"item",user);
  assert.ok(editor.includes(g.item));assert.ok(editor.includes('value="'+g.unit+'" selected'));
  assert.ok(offerUnits(category).includes(g.unit));
  assert.equal(editor.includes('name="bookable"'),["stay","transport"].includes(g.id));
  assert.equal(editor.includes('name="capacity"'),!["food","shop"].includes(g.id));
  assert.doesNotMatch(editor,/Photo credit|Offer photo URL|Photo rights/);
  const html=publicBusinessProfile(r,{destination:dest});
  assert.ok(html.includes(c.heading.replaceAll('&','&amp;')));assert.ok(html.includes(c.ask.replaceAll('&','&amp;')));
  assert.match(html,/Business &lt;test&gt;/);assert.doesNotMatch(html,/Business <test>/);
  assert.match(html,/₹1,250/);assert.match(html,/href="tel:\+919876543210"/);
  assert.match(html,/href="#login\/businesses\/business"/);
  assert.doesNotMatch(html,/#book\/|id="l-inquiry"/);
  const own=publicBusinessProfile(r,{user,own:true});
  assert.match(own,/Public listing preview/);assert.doesNotMatch(own,/id="l-inquiry"|data-pb-ask=/);
 });
}
test("gallery supports zero, one and six photos; only real published media",()=>{
 const ids="abcdef".split("").map(x=>x.repeat(32));
 const r={id:"business",data:{title:"Local listing",category:"Hotel",district:"Dhar",offers:[]},inquiry_enabled:true};
 assert.match(publicBusinessProfile(r),/pb-no-photo/);assert.doesNotMatch(publicBusinessProfile(r),/<img/);
 assert.equal(listingImages({...r.data,mediaId:ids[0]}).length,1);
 assert.equal(listingImages({...r.data,mediaIds:ids}).length,6);
 assert.match(publicBusinessProfile({...r,data:{...r.data,mediaIds:ids}}),/View all 6 photos/);
 assert.deepEqual(listingImages({image:"javascript:alert(1)"}),[]);
});
test("booking action requires supported category, verified owner and eligible item",()=>{
 const offer={id:"item",name:"Item",price:"500",quantity:2,unit:"per night",bookable:true,available:true};
 const r={id:"b",booking_enabled:true,inquiry_enabled:true,data:{title:"Example",category:"Hotel",offers:[offer]}};
 assert.match(publicBusinessProfile(r),/#book\/b\/item/);
 assert.doesNotMatch(publicBusinessProfile({...r,booking_enabled:false}),/#book\//);
 assert.doesNotMatch(publicBusinessProfile({...r,data:{...r.data,category:"Restaurant"}}),/#book\//);
 assert.doesNotMatch(publicBusinessProfile({...r,data:{...r.data,offers:[{...offer,price:"0"}]}}),/#book\//);
});
