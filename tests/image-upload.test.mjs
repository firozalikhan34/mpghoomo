import test from "node:test";
import assert from "node:assert/strict";
import {IMAGE_ACCEPT,imageUploadType,isImageUpload,checkedImageType,normalizedImageBlob} from "../image-upload.mjs";
test("file picker and canonical image MIME cover AVIF, WebP and Windows JFIF",()=>{
 for(const ext of ["jpg","jpeg","png","webp","avif","jfif"])assert.ok(IMAGE_ACCEPT.split(",").includes("."+ext));
 for(const [type,name,want] of [
  ["image/avif","photo.avif","image/avif"],["image/webp","photo.webp","image/webp"],
  ["image/jfif","photo.jfif","image/jpeg"],["image/pjpeg","photo.jfif","image/jpeg"],
  ["","PHOTO.JFIF","image/jpeg"],["application/octet-stream","cover.AVIF","image/avif"],
  ["","cover.WEBP","image/webp"],["image/jpeg","photo.jpg","image/jpeg"]
 ]){assert.equal(imageUploadType({name,type}),want);assert.equal(isImageUpload({name,type}),true);}
 for(const file of [{name:"x.svg",type:"image/svg+xml"},{name:"x.gif",type:"image/gif"},{name:"x.avif",type:"text/html"},{name:"x.exe",type:""},{name:"x.pdf",type:"application/pdf"}]){
  assert.equal(isImageUpload(file),false);assert.throws(()=>checkedImageType(file));
 }
 const raw=new Blob([new Uint8Array([1,2,3])],{type:"image/jfif"});
 const normalized=normalizedImageBlob(raw);
 assert.equal(normalized.type,"image/jpeg");assert.equal(normalized.size,raw.size);
});
