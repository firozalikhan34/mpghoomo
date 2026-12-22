import test from "node:test";
import assert from "node:assert/strict";
import {rankSponsored,sponsorBadge,sponsorContacts} from "../local-sponsorship.mjs";
import {sponsorPage} from "../live/sponsorship-ui.mjs";
import {adminSponsorPage} from "../admin/sponsorship.mjs";
const items=Array.from({length:12},(_,i)=>({id:"business-"+i}));
const sponsors=items.slice(0,6).map(x=>({business_id:x.id,ticket:"ticket-"+x.id}));
test("fair destination placement rotates and never duplicates, with fixed sparse slots",()=>{
 const first=new Set(),counts=new Map();
 for(let seed=0;seed<200;seed++){
  const rows=rankSponsored(items,sponsors,seed);
  assert.deepEqual(rows.flatMap((r,i)=>r.sponsor?[i+1]:[]),[1,4,8]);
  assert.equal(new Set(rows.map(x=>x.item.id)).size,12);
  first.add(rows[0].item.id);
  rows.filter(x=>x.sponsor).forEach(x=>counts.set(x.item.id,(counts.get(x.item.id)||0)+1));
  assert.deepEqual(rows,rankSponsored(items,sponsors,seed));
 }
 assert.equal(first.size,6);assert.equal(counts.size,6);
 assert.ok([...counts.values()].every(n=>n>55&&n<145));
});
test("one sponsor first; short lists have one slot; other destination and category IDs cannot leak",()=>{
 const short=rankSponsored(items.slice(0,3),sponsors,10);
 assert.equal(short.filter(x=>x.sponsor).length,1);
 assert.ok(short[0].sponsor);
 assert.equal(rankSponsored(items,[sponsors[4]],10)[0].item.id,sponsors[4].business_id);
 assert.ok(rankSponsored(items.slice(8),sponsors,10).every(x=>!x.sponsor));
 const external=[{name:"A"},{name:"B"}];assert.deepEqual(rankSponsored(external,[],10).map(x=>x.item),external);
 assert.match(sponsorBadge(sponsors[0]),/Sponsored/);
 assert.match(sponsorContacts(sponsors[0],"+919876543210"),/wa\.me\/919876543210/);
 assert.equal(sponsorContacts(sponsors[0],"bad"),"");
});
test("promotion form supports manual help and paid packages without requiring email",()=>{
 const data={businesses:[{id:"b",name:"Business",destination:"Choral",available:true}],packages:[{id:"15d",days:15,amount:9900},{id:"30d",days:30,amount:17900},{id:"180d",days:180,amount:79900}],support_phone:"+919876543210",campaigns:[],online:false};
 const html=sponsorPage(data,"b");
 assert.match(html,/₹99/);assert.match(html,/₹179/);assert.match(html,/₹799/);
 assert.match(html,/href="tel:\+919876543210"/);
 assert.doesNotMatch(html,/Continue to payment/);
 assert.match(sponsorPage({...data,online:true},"b"),/Continue to payment/);
 assert.match(adminSponsorPage({settings:{prices:{"15d":9900,"30d":17900,"180d":79900},capacity:6,overrides:{},support_phone:""},businesses:data.businesses,campaigns:[],gross_paid:0}),/Full package payment has been received/);
});
