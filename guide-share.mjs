import {captureInvite} from "./growth-core.mjs";
import {shareLink,showShareResult} from "./share-tools.mjs";
captureInvite(location.href);
const canonical=document.querySelector('link[rel="canonical"]')?.href||location.href.split("?")[0].split("#")[0];
document.querySelectorAll("[data-guide-share]").forEach(b=>b.addEventListener("click",async()=>{const result=await shareLink({title:document.title,text:document.querySelector('meta[name="description"]')?.content||"Explore Madhya Pradesh with MPGhoomo.",url:canonical});showShareResult(document.querySelector("[data-guide-status]"),result,canonical);}));
