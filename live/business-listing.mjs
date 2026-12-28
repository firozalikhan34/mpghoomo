import {IMAGE_ACCEPT,isImageUpload,checkedImageType} from "../image-upload.mjs";
// Owner-friendly business details and photo submission.
import {request} from "./client.mjs";
import {businessOptions} from "../business-types.mjs";
import {businessStatus} from "./business-status.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export const MAX_BUSINESS_PHOTOS=6;
const isId=v=>typeof v==="string"&&/^[a-f0-9]{32}$/.test(v);
const url=id=>"/api/v1/media/"+id;
export function businessPhotoIds(d={}){
 return [...new Set([...(Array.isArray(d.mediaIds)?d.mediaIds:[]),d.mediaId].filter(isId))].slice(0,MAX_BUSINESS_PHOTOS);
}
export function nationalMobile(value){
 const v=String(value||"").replace(/[\s()-]/g,"");
 if(/^(?:\+?91)[6-9]\d{9}$/.test(v))return v.slice(-10);
 return v;
}
const options=(dests,value)=>'<option value="">Choose a tourist place</option>'+dests.map(r=>'<option value="'+E(r.id)+'" '+(r.id===value?"selected":"")+'>'+E(r.data.title+" · "+r.data.district)+'</option>').join("");
const input=(name,label,v,attrs="")=>'<label>'+label+'<input name="'+name+'" value="'+E(v||"")+'" '+attrs+'></label>';
export function businessListingForm(r,dests){
 const d=r?.data||{},archived=r?.status==="archived";
 const status=r?businessStatus(r):null;
 return '<section class="l-business-details"><div class="l-listing-heading"><a href="#workspace" class="l-link">← My business</a><p class="l-kicker">YOUR LOCAL BUSINESS</p><h1>'+E(r?d.title:"Add your business")+'</h1><p>Share the details travelers need to find and contact you.</p>'+(r?'<span class="l-state">'+E(status.label)+'</span>':"")+(r?.review_note?'<p class="l-notice">'+E(r.review_note)+'</p>':"")+(r?.published?'<p class="l-small">Your currently published information stays visible until the new details are approved.</p>':"")+'</div><form id="l-business-details" class="l-panel"><fieldset '+(archived?"disabled":"")+'><div class="l-listing-section"><h2>1. Business details</h2><div class="l-fields">'+input("title","Business name *",d.title,'required maxlength="160" autocomplete="organization"')+'<label>Business type *<select name="category" required><option value="">Choose business type</option>'+businessOptions(d.category)+'</select></label><label>Nearest tourist destination *<select name="destinationId" required>'+options(dests,d.destinationId)+'</select></label>'+input("location","Full address / village / town *",d.location,'required maxlength="300" autocomplete="street-address"')+'</div><label>About your business<textarea name="description" maxlength="2000" rows="4" placeholder="Tell visitors what makes your business special.">'+E(d.description||"")+'</textarea></label><label>Mobile number (optional)<span class="l-phone-row"><span aria-hidden="true">+91</span><input name="public_contact" type="tel" inputmode="numeric" autocomplete="tel-national" pattern="[6-9][0-9]{9}" maxlength="18" value="'+E(nationalMobile(d.public_contact))+'" placeholder="10-digit mobile number"></span><small class="l-small">This number will be visible to travelers if provided.</small></label><details class="l-listing-extra"><summary>Other details (optional)</summary>'+input("hours","Opening hours",d.hours,'maxlength="300" placeholder="e.g. 9 AM – 8 PM"')+input("website","Website",d.website,'type="url" maxlength="800" placeholder="https://"')+'</details></div><div class="l-listing-section"><h2>2. Business photos</h2><p>Show your rooms, shop, food or services. Add up to '+MAX_BUSINESS_PHOTOS+' photos. The first photo is your cover.</p><label class="l-listing-upload">Choose photos<input type="file" id="l-business-photos" multiple accept="'+IMAGE_ACCEPT+'"></label><p class="l-small">JPG, PNG, WebP, AVIF or JFIF · up to 3 MB each</p><div class="l-business-thumbs" data-business-thumbs></div><p class="l-small" data-business-photo-status role="status"></p><label class="l-check" data-business-permission hidden><input type="checkbox" name="photo_permission"> I have permission to share these photos on MPGhoomo.</label></div><div class="l-listing-submit"><p class="l-small">'+((r?.onboarding_due??!r)?"New listings require a one-time ₹249 onboarding fee. Pay securely via Cashfree after saving your details. Review starts only after verified payment.":"Your information goes directly to our team for approval.")+'</p><button class="l-btn" type="submit" '+(!dests.length?"disabled":"")+'>'+((r?.onboarding_due??!r)?"Save & pay ₹249":r?.published?"Submit changes for approval":"Submit for approval")+'</button><a href="#workspace" class="l-link">Back to my business</a><p data-business-submit-status role="alert"></p></div></fieldset></form></section>';
}
const states=new WeakMap();
export function bindBusinessListing(form,d={}){
 if(!form)return;
 const ids=businessPhotoIds(d),state={ids,pending:false};states.set(form,state);
 const picker=form.querySelector("#l-business-photos"),box=form.querySelector("[data-business-thumbs]"),permission=form.elements.photo_permission,permissionWrap=form.querySelector("[data-business-permission]"),status=form.querySelector("[data-business-photo-status]"),submit=form.querySelector('button[type="submit"]');
 const mobile=form.elements.public_contact;
 mobile.addEventListener("input",()=>{const v=nationalMobile(mobile.value);if(v!==mobile.value)mobile.value=v;});
 function redraw(){
  box.innerHTML=state.ids.map((id,i)=>'<figure><img src="'+url(id)+'" alt="Business photo '+(i+1)+'"><figcaption>'+(i===0?'<strong>Cover photo</strong>':'<button class="l-link" type="button" data-business-cover="'+id+'">Make cover</button>')+'<button class="l-link" type="button" data-business-remove="'+id+'">Remove</button></figcaption></figure>').join("");
  permissionWrap.hidden=!state.ids.length;permission.required=!!state.ids.length;
  picker.disabled=state.pending||state.ids.length>=MAX_BUSINESS_PHOTOS;
 }
 box.addEventListener("click",e=>{const b=e.target.closest("button");if(!b||state.pending)return;const id=b.dataset.businessRemove||b.dataset.businessCover;if(!state.ids.includes(id))return;state.ids=state.ids.filter(x=>x!==id);if(b.dataset.businessCover)state.ids.unshift(id);permission.checked=false;redraw();status.textContent=state.ids.length+" photos selected.";});
 picker.addEventListener("change",async()=>{
  if(state.pending)return;
  const files=[...picker.files];picker.value="";if(!files.length)return;
  if(files.length>MAX_BUSINESS_PHOTOS-state.ids.length){status.textContent="Choose at most "+(MAX_BUSINESS_PHOTOS-state.ids.length)+" more photos.";return;}
  if(files.some(f=>!isImageUpload(f)||f.size>3*1024*1024)){status.textContent="Choose JPG, PNG, WebP, AVIF or JFIF photos up to 3 MB each.";return;}
  state.pending=true;submit.disabled=true;picker.disabled=true;permission.checked=false;
  let completed=0;
  try{for(const file of files){status.textContent="Uploading "+(completed+1)+" of "+files.length+" photos…";const result=await request("/media",{method:"POST",body:file,type:checkedImageType(file)});if(!isId(result.id))throw Error("Photo upload failed.");state.ids.push(result.id);completed++;redraw();}status.textContent=state.ids.length+" photos ready.";}
  catch(e){status.textContent=e.message+" · "+completed+" uploaded successfully.";}
  finally{state.pending=false;submit.disabled=false;redraw();}
 });
 redraw();
}
export async function submitBusinessDetails(form,r){
 const state=states.get(form);if(!state||state.pending)throw Error("Finish uploading photos before submitting.");
 const data=Object.fromEntries(new FormData(form));
 const payload={title:data.title,category:data.category,destinationId:data.destinationId,location:data.location,description:data.description||"",public_contact:nationalMobile(data.public_contact),hours:data.hours||"",website:data.website||"",photo_ids:state.ids,photo_permission:form.elements.photo_permission.checked,...(r?{version:r.version}:{})};
 return request(r?"/business-listings/"+encodeURIComponent(r.id):"/business-listings",{method:r?"PUT":"POST",data:payload});
}
export function businessGallery(d){
 const ids=businessPhotoIds(d);if(!ids.length)return "";
 return '<div class="l-business-gallery" aria-label="Business photos">'+ids.map((id,i)=>'<a href="'+url(id)+'" target="_blank" rel="noopener"><img src="'+url(id)+'" alt="'+E(d.title)+' · photo '+(i+1)+'" loading="lazy"></a>').join("")+'</div>';
}
