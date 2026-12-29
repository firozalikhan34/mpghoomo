import test from "node:test";
import assert from "node:assert/strict";
import {recordImageStatus} from "../admin/record-image-status.mjs";
const mediaId="a".repeat(32);
test("live uploaded and external cover references count as images",()=>{
 for(const url of ["/api/v1/media/"+mediaId,"https://example.org/photo.avif"]){
  const s=recordImageStatus({published:true,published_image:url,data:{image:url}});
  assert.equal(s.label,"Image added");assert.equal(s.tone,"approved");
 }
});
test("pending images are not mistaken for live photos",()=>{
 for(const record of [{published:true,published_image:"",data:{mediaId}},{published:false,published_image:"",data:{image:"https://example.org/photo.jpg"}}])
  assert.equal(recordImageStatus(record).label,"Draft only");
});
test("missing cover, local illustration and old API response",()=>{
 for(const data of [{},{image:""},{image:"./assets/journey-pattern.svg"},{image:"javascript:alert(1)"},{mediaId:"invalid"}])
  assert.equal(recordImageStatus({published:true,published_image:data.image||"",data}).label,"Missing image");
 assert.equal(recordImageStatus({published:true,data:{mediaId}}).label,"Unknown");
 assert.equal(recordImageStatus({published:true,published_image:"/api/v1/media/"+mediaId,data:{}}).label,"Image added");
});
