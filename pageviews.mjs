import {LIVE_MODE} from "./live-mode.mjs";
// Each displayed route gets a random receipt. No cookies or persistent visitor ID.
let current=null;
export function explorerViewKey(hash,isHome=false){
 const route=String(hash||"").replace(/^#\/?/,"").split("?")[0]||"home";
 return isHome?"explorer:home":"explorer:"+route;
}
export function liveViewKey(hash){
 const route=String(hash||"").replace(/^#\/?/,"").split("?")[0]||"browse";
 return /^(?:browse(?:\/[^/]+(?:\/\d+)?)?|destination\/[a-zA-Z0-9_-]+|listing\/(?:businesses|creators|reels|destinations)\/[a-zA-Z0-9_-]+|reviews\/[a-zA-Z0-9_-]+|suggest|submit-entry)$/.test(route)?"live:"+route:null;
}
function allowed(){
 if(!LIVE_MODE||navigator.globalPrivacyControl===true||navigator.doNotTrack==="1"||navigator.doNotTrack==="yes")return false;
 try{return sessionStorage.getItem("mpghoomo.live.metrics")!=="0";}catch{return true;}
}
function transmit(view,retry=true){
 if(!allowed())return;
 fetch("/api/v1/pageviews",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify({view_id:view.id,surface:view.surface}),keepalive:true})
 .then(r=>{if(r.status>=500&&retry)setTimeout(()=>transmit(view,false),1000);}).catch(()=>{if(retry)setTimeout(()=>transmit(view,false),1000);});
}
function flush(){
 if(!current||current.sent||document.visibilityState!=="visible"||document.prerendering||!allowed())return;
 current.sent=true;
 try{
  const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
  transmit({...current,id});
 }catch{} // Analytics must never interfere with public page rendering.
}
export function recordPageView(key,surface){
 if(!key){current=null;return;}
 if(current?.key===key){flush();return;}
 current={key,surface,sent:false};flush();
}
if(typeof document!=="undefined"){
 document.addEventListener("visibilitychange",flush);
 document.addEventListener("prerenderingchange",flush);
 window.addEventListener("pageshow",e=>{if(e.persisted&&current){current.sent=false;flush();}});
 // Standalone server-rendered public guides and trust pages. The root and live
 // SPA register only after their actual content has been rendered.
 if(document.body?.classList.contains("g9-guide")&&location.pathname!=="/"&&!/^\/(admin|live|api)\//.test(location.pathname))
  recordPageView("guide:"+location.pathname,"guide");
}
