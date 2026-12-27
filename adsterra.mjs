import {request} from "./live/client.mjs";
const sizes={mobile:[320,50],desktop:[728,90],rectangle:[300,250],native:[728,250]};
let config;
export async function mountAdsterra(target,placement){
 if(!target)return;
 try{
  const cfg=await (config||=request("/adsterra").catch(e=>{config=null;throw e;}));
  if(!target.isConnected||!cfg.enabled||!cfg[placement])return;
  const key=placement==="home"?(target.clientWidth>=728?"desktop":"mobile"):placement==="destination"?"rectangle":"native";
  const code=cfg.codes?.[key];if(!code)return;
  const [w,h]=sizes[key];if(key!=="native"&&target.clientWidth<w)return;
  const button=document.createElement("button");button.type="button";button.textContent="Allow optional advertising";
  const show=()=>{
   if(!target.isConnected)return;
   const frame=document.createElement("iframe");frame.title="Advertisement";frame.setAttribute("sandbox","allow-scripts allow-popups");frame.referrerPolicy="no-referrer";frame.loading="lazy";
   frame.style.cssText="display:block;border:0;margin:0 auto;width:"+Math.min(w,target.clientWidth)+"px;height:"+h+"px;max-width:100%";
   frame.srcdoc='<!doctype html><html><meta name="viewport" content="width=device-width"><body style="margin:0;text-align:center">'+code+'</body></html>';
   const label=document.createElement("small");label.textContent="Advertisement";target.replaceChildren(label,frame);
  };
  let allowed=false;try{allowed=localStorage.getItem("mpghoomo.adsterra.consent")==="yes";}catch{}
  if(allowed){show();return;}
  button.onclick=()=>{try{localStorage.setItem("mpghoomo.adsterra.consent","yes");}catch{}show();};const info=document.createElement("a");info.href="/privacy.html";info.textContent=" Advertising privacy choices";target.append(button,info);
 }catch(e){console.warn("Optional advertising unavailable",e);}
}
for(const el of document.querySelectorAll("[data-adsterra]"))mountAdsterra(el,el.dataset.adsterra);
