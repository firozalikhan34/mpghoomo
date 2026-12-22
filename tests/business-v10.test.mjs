import test from "node:test";
import assert from "node:assert/strict";
import {businessTypes,groupFor,directoryGroup,catalogStats,businessOptions} from "../business-types.mjs";
import {createShop,upsertItem,directoryMatches} from "../business-store.mjs";
import {renderBusinessRoute} from "../business.mjs";
import {businessRegistration,businessDashboard,businessAccount,offerEditor} from "../live/business-ui.mjs";
test("27 unique types in seven workflows",()=>{assert.equal(new Set(businessTypes).size,27);assert.equal(new Set(businessTypes.map(x=>groupFor(x).id)).size,7);assert.equal(groupFor("Hotel").catalogue,"Rooms & stays");assert.equal(groupFor("Local shop").catalogue,"Products & stock");assert.equal(groupFor("Taxi / cab").catalogue,"Vehicles & rides");assert.ok(businessOptions().includes("<optgroup"));});
test("preview requires destination and renders category-specific workspace",()=>{const html=renderBusinessRoute("business",null).body;assert.match(html,/name="destinationId" required/);assert.match(html,/Mobile OTP required/);for(const type of ["Hotel","Restaurant","Local shop","Taxi / cab"]){const s=createShop({name:"Test",category:type,village:"Kalakund",district:"Indore",destinationId:"kalakund"},"sample");assert.ok(s);assert.ok(renderBusinessRoute("business/dashboard",s).body.includes(groupFor(type).dashboard));assert.ok(renderBusinessRoute("business/catalogue",s).body.includes(groupFor(type).quantity));assert.ok(directoryMatches(s,"",directoryGroup(type)));}});
test("inventory persists in preview and actual studio renders offers",()=>{let s=createShop({name:"Hotel",category:"Hotel",village:"Kalakund",district:"Indore",destinationId:"kalakund"},"sample");s=upsertItem(s,{name:"Deluxe",price:"1200",quantity:"5"},"room");assert.equal(catalogStats("Hotel",s.items).quantity,5);const r={id:"hotel",status:"draft",data:{title:"Hotel",category:"Hotel",district:"Indore",offers:[{id:"room",name:"Deluxe",price:"1200",quantity:5,available:true}]}};assert.match(businessDashboard({name:"Owner",business_phone_required:false},[{...r,kind:"businesses"}]),/Manage rooms/);assert.match(offerEditor(r,"room"),/Guests per room/);assert.match(offerEditor(r,"room"),/Room units offered/);});
test("live registration requires destination and phone control",()=>{const html=businessRegistration([{id:"kalakund",data:{title:"Kalakund",district:"Indore"}}],"kalakund");assert.match(html,/name="destinationId" required/);assert.match(html,/data-otp-send/);assert.match(html,/data-otp-confirm/);assert.match(html,/value="kalakund" selected/);assert.match(businessRegistration([]),/disabled/);});

test("optional OTP testing allows signup without Firebase controls while retaining unverified status",()=>{const dests=[{id:"kalakund",data:{title:"Kalakund",district:"Indore"}}];const html=businessRegistration(dests,"kalakund",{required:false,configured:false});assert.match(html,/Mobile verification · Optional for testing/);assert.doesNotMatch(html,/data-otp-send/);assert.match(html,/Create my business account/);assert.match(businessRegistration(dests,"",{required:false,configured:true}),/data-otp-send/);assert.match(businessAccount({name:"Tester",phone_verified:false}),/Mobile: Not verified/);});

import {businessListingForm,businessPhotoIds,nationalMobile,businessGallery} from "../live/business-listing.mjs";
test("simple listing form has a single approval action and no editorial fields",()=>{const id="a".repeat(32),d={title:"Hotel",category:"Hotel",destinationId:"mandu",location:"Main road",public_contact:"+919876543210",mediaId:id};const html=businessListingForm({data:d,status:"draft"},[{id:"mandu",data:{title:"Mandu",district:"Dhar"}}]);assert.match(html,/Submit for approval/);assert.match(html,/id="l-business-photos" multiple/);assert.match(html,/value="9876543210"/);assert.match(html,/\+91/);assert.match(html,/value="Hotel" selected/);assert.doesNotMatch(html,/Original source URL|External HTTPS photo URL|Photo credit|Save draft|Apply decision/);assert.deepEqual(businessPhotoIds(d),[id]);assert.deepEqual(businessPhotoIds({mediaIds:[id,"b".repeat(32)],mediaId:id}),[id,"b".repeat(32)]);assert.equal(nationalMobile("+91 98765 43210"),"9876543210");assert.equal(nationalMobile("919876543210"),"9876543210");assert.match(businessGallery(d),new RegExp("/api/v1/media/"+id));});

import {businessStatus,canManageBusiness} from "../live/business-status.mjs";
import {bookingLinks} from "../live/commerce-ui.mjs";
test("business publication state is never confused with pending updates",()=>{
 assert.equal(businessStatus({status:"approved",published:true}).label,"Live");
 assert.equal(businessStatus({status:"review",published:true}).label,"Live · updates in review");
 assert.equal(businessStatus({status:"approved",published:false}).label,"Approved · not yet live");
 assert.equal(businessStatus({status:"review",published:false}).label,"Pending approval");
 assert.equal(canManageBusiness({phone_verified:false,business_phone_required:true}),false);
 assert.equal(canManageBusiness({phone_verified:false,business_phone_required:false}),true);
 const r={id:"hotel",kind:"businesses",status:"review",published:true,data:{title:"Hotel",category:"Hotel",district:"Indore",offers:[]}};
 const html=businessDashboard({name:"Owner",business_phone_required:false},[r]);
 assert.match(html,/Live · updates in review/);assert.match(html,/View live listing/);assert.match(html,/Customer enquiries/);
 assert.doesNotMatch(html,/Following creators|Submit Your Entry|Delete account/);
 assert.match(businessDashboard({name:"Owner",business_phone_required:true,phone_verified:false},[r]),/Verify mobile/);
 assert.doesNotMatch(businessDashboard({name:"Owner",business_phone_required:true,phone_verified:false},[r]),/href="#offers\/hotel"/);
});
test("catalogue editor has plain fields and verified booking controls",()=>{
 const mid="a".repeat(32),r={id:"hotel",status:"approved",published:true,published_bookable_ids:["room"],data:{title:"Hotel",category:"Hotel",mediaId:mid,offers:[{id:"room",name:"Deluxe",price:"1000",unit:"per night",quantity:2,available:true,bookable:true}]}};
 const html=offerEditor(r,"room",{phone_verified:false});
 assert.match(html,/Save & submit changes/);assert.match(html,/Business cover photo/);assert.doesNotMatch(html,/Photo credit|Photo rights|Offer photo URL|Availability calendar/);
 assert.match(offerEditor(r,"room",{phone_verified:true}),/Availability calendar/);
 const pub={id:r.id,data:r.data,inquiry_enabled:true,booking_enabled:false};
 assert.equal(bookingLinks(pub),"");assert.match(bookingLinks({...pub,booking_enabled:true}),/Check availability/);
});

import {mobileNational,phoneMarkup} from "../live/phone.mjs";
test("business signup requires a private mobile even without SMS, with optional email",()=>{const html=businessRegistration([{id:"kalakund",data:{title:"Kalakund",district:"Indore"}}],"kalakund",{required:false,configured:false});assert.match(html,/name="mobile"[^>]*required/);assert.match(html,/Email \(optional\)/);assert.doesNotMatch(html,/name="email"[^>]*required/);assert.equal(mobileNational("+91 98765 43210"),"9876543210");assert.equal(mobileNational("919876543210"),"9876543210");assert.match(phoneMarkup({required:true,configured:true,initial:"+919876543210",locked:true}),/value="9876543210" readonly/);assert.doesNotMatch(businessAccount({name:"Vendor",mobile:"+919876543210",email:"",phone_verified:false}),/data-verify-email/);assert.match(businessAccount({name:"Legacy",email:"legacy@example.test",business_phone_required:false}),/id="l-link-mobile"/);});
