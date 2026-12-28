import {request} from "./client.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const orderAction=(id,action)=>request("/orders/"+encodeURIComponent(id)+"/action",{method:"POST",data:{action}});
const validURL=v=>typeof v==="string"&&/^https:\/\/payments(?:-test)?\.cashfree\.com\//.test(v);
const btn=(action,title)=>'<button type="button" class="l-btn" data-onboarding-action="'+action+'">'+title+'</button>';
export async function loadOnboarding(id,callback=false){
 const path="/business-onboarding/"+encodeURIComponent(id);
 let v=await request(path),refreshError="";
 if(callback&&v.order&&v.due){
  try{await orderAction(v.order.id,"refresh");v=await request(path);}catch(e){refreshError=e.message;}
 }
 const o=v.order,s=o?.status,active=["payment_pending","payment_review","refund_required","cancel_requested"].includes(s);
 const open=s==="payment_pending"&&validURL(o.payment_url)?'<a class="l-btn" href="'+E(o.payment_url)+'" target="_blank" rel="noopener noreferrer">Open Cashfree checkout</a>':"";
 const pay=active?s==="payment_pending"&&!open?btn("pay","Open secure checkout"):"":v.configured&&v.ready?btn("pay","Pay ₹249 with Cashfree"):"";
 const check=active?btn("refresh","Verify payment status"):"";
 return '<section class="l-panel"><a href="#workspace" class="l-link">← Business dashboard</a><p class="l-kicker">ONE-TIME BUSINESS ONBOARDING</p><h1>'+E(v.title)+'</h1><h2>₹249</h2><p>One-time onboarding fee for this business listing. No recurring fee. Your business still requires editorial approval.</p><p><a href="../terms.html" target="_blank" rel="noopener">Terms and conditions</a> · <a href="../refund-policy.html" target="_blank" rel="noopener">Refund policy</a></p>'+(v.due?'<p>Payment status: <strong>'+E(s?.replaceAll("_"," ")||"Not paid")+'</strong></p>'+(!v.ready?'<p>Complete your business details first.</p><a href="#edit/'+E(id)+'">Edit business details</a>':!v.configured&&!active?'<p class="l-notice">Checkout is currently unavailable. Your details remain saved; contact MPGhoomo support.</p>':"")+'<div class="l-actions" data-onboarding-controls>'+pay+open+check+(s==="payment_pending"?btn("cancel","Cancel unpaid attempt"):"")+'</div><p class="l-small">Use Verify payment status after returning from Cashfree. Do not pay twice while an earlier payment is unresolved.</p>':'<p class="l-notice">No onboarding payment is due. If you have completed your details, check the dashboard for review status.</p><a href="#workspace" class="l-btn">My business</a>')+'<p data-onboarding-status role="status">'+E(refreshError)+'</p></section>';
}
export function bindOnboarding(root,id,refresh){
 const controls=root.querySelector("[data-onboarding-controls]");if(!controls)return;let busy=false;
 controls.addEventListener("click",async e=>{
  const b=e.target.closest("[data-onboarding-action]");if(!b||busy)return;
  const action=b.dataset.onboardingAction,buttons=[...controls.querySelectorAll("button")],status=root.querySelector("[data-onboarding-status]");busy=true;buttons.forEach(x=>x.disabled=true);
  try{
   const path="/business-onboarding/"+encodeURIComponent(id);
   let v=await request(path);
   if(action==="pay"){if(!v.order||!["payment_pending","payment_review","refund_required","cancel_requested"].includes(v.order.status))v=await request(path,{method:"POST"});
    if(v.due&&v.order?.status==="payment_pending"){const o=await orderAction(v.order.id,"pay");if(o.status==="payment_pending"&&validURL(o.payment_url)){location.assign(o.payment_url);return;}}
   }else if(v.order){if(action==="cancel"&&!confirm("Cancel this unpaid payment attempt?"))return;await orderAction(v.order.id,action);}
   await refresh();
  }catch(err){status.textContent=err.message;}
  finally{busy=false;buttons.forEach(x=>x.disabled=false);}
 });
}
