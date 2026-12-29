import {request} from "../live/client.mjs";
import {IMAGE_ACCEPT,checkedImageType} from "../image-upload.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const field=(name,label,v,type="text",max=200,required=false)=>'<label>'+label+'<input type="'+type+'" name="'+name+'" value="'+E(v)+'" maxlength="'+max+'" '+(required?"required":"")+'></label>';
const area=(name,label,v,max=6000,required=false)=>'<label>'+label+'<textarea name="'+name+'" maxlength="'+max+'" rows="4" '+(required?"required":"")+'>'+E(v)+'</textarea></label>';
const publicPath=id=>"/guides/events/"+encodeURIComponent(id)+"/";
const validImage=v=>typeof v==="string"&&(/^https:\/\/[^\s<>"']+$/.test(v)||/^\/api\/v1\/media\/[a-f0-9]{32}$/.test(v));
function imagePreview(e){
 return validImage(e.image_url)?'<img src="'+E(e.image_url)+'" alt="Event cover preview"><p>'+E(e.image_kind==="destination"?"Destination photo (context)":"Festival photo / poster")+'</p>':'<div class="event-preview-empty">No image attached. Choose a file to add a cover.</div>';
}
function imageEditor(e){
 return '<div class="wide event-media-editor"><div><h3>Event cover image / poster</h3><p class="small">Upload JPG, JPEG, PNG, WebP, AVIF or JFIF (up to 3 MB). Save event to publish.</p><div data-event-preview class="event-image-preview">'+imagePreview(e)+'</div></div><div class="event-media-fields"><label>Upload image<input type="file" data-event-upload accept="'+IMAGE_ACCEPT+'"></label><button type="button" class="btn outline" data-event-remove>Remove image</button><p class="small" data-event-upload-status role="status"></p>'+field("image_url","Image URL (optional; filled automatically on upload)",e.image_url,"text",800)+'<label>Image type<select name="image_kind"><option value="event" '+(e.image_kind!=="destination"?"selected":"")+'>Festival photo / poster</option><option value="destination" '+(e.image_kind==="destination"?"selected":"")+'>Destination photo (context)</option></select></label>'+field("image_credit","Image credit (optional)",e.image_credit,"text",300)+field("image_source","Image source URL (optional)",e.image_source,"url",800)+field("image_license_url","Image licence URL (optional)",e.image_license_url,"url",800)+'</div></div>';
}
function eventForm(e={}){
 return '<form data-event-id="'+E(e.id||"")+'" class="event-editor"><div class="fields">'+imageEditor(e)+field("title","Event name",e.title,"text",160,true)+field("hindi_title","Hindi event name (optional)",e.hindi_title,"text",160)+field("location","Location / venue",e.location,"text",200,true)+field("city","City / town (optional)",e.city,"text",160)+field("start_date","Start date",e.start_date,"date",200,true)+field("end_date","End date",e.end_date,"date",200,true)+field("source_url","Official source URL (optional)",e.source_url,"url",800)+'<label>Admission<select name="admission">'+[["unknown","Not specified"],["free","Free entry"],["paid","Paid entry"]].map(([v,t])=>'<option value="'+v+'" '+((e.admission||"unknown")===v?"selected":"")+'>'+t+'</option>').join("")+'</select></label>'+field("entry_info","Entry / ticket details (optional)",e.entry_info,"text",500)+'</div>'+area("description","Short description (homepage and search)",e.description,1200,true)+area("details","Full event description (optional)",e.details)+area("schedule","Day-wise schedule (optional — one day or activity per line)",e.schedule)+area("visit_tips","Travel and visit tips (optional)",e.visit_tips,2000)+'<label class="check-field"><input type="checkbox" name="enabled" '+(e.enabled!==false?"checked":"")+'> Publish this event and show it on homepage while active</label><p class="small" data-event-form-status role="status"></p><div class="actions"><button class="btn primary" type="submit">'+(e.id?"Save event":"Add event")+'</button>'+(e.id?'<button class="btn" type="submit" value="delete" formnovalidate>Delete event</button>'+(e.enabled?'<a class="btn outline" href="'+E(publicPath(e.id))+'" target="_blank" rel="noopener">View public event ↗</a>':""):"")+'</div></form>';
}
export function eventAdminView(cfg){
 return '<div id="event-admin"><section class="panel"><h2>Homepage event section</h2><form id="event-section"><label class="check-field"><input type="checkbox" name="enabled" '+(cfg.enabled?"checked":"")+'> Enable events & festivals section</label><p>This switch only hides the homepage section. Enabled event pages and their archive remain available for search engines. Disable an individual event to unpublish it. Ended events leave the homepage after their final day (IST).</p><div class="actions"><button class="btn primary" type="submit">Save section settings</button><a class="btn outline" href="/guides/events/" target="_blank" rel="noopener">View public events ↗</a></div></form><p data-event-status role="status"></p></section><section class="panel"><h2>Add event</h2>'+eventForm()+'</section><section class="panel"><h2>Existing events ('+cfg.events.length+')</h2>'+cfg.events.map(e=>'<details><summary><strong>'+E(e.title)+'</strong> · '+E(e.start_date)+' – '+E(e.end_date)+' · '+(e.enabled?"Published":"Disabled")+'</summary>'+eventForm(e)+'</details>').join("")+'</section></div>';
}
function newId(title,start,events){
 const slug=String(title||"").normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"").slice(0,55).replace(/-$/,"")||"event";
 const year=String(start||"").slice(0,4);
 const stem=slug.endsWith("-"+year)?slug:slug+"-"+year;
 let id=stem,n=2;while(events.some(e=>e.id===id))id=stem+"-"+n++;
 return id;
}
export function bindEventAdmin(root,cfg,refresh){
 const box=root.querySelector("#event-admin");let busy=false;
 function lock(on){busy=on;box.querySelectorAll('button[type="submit"],[data-event-upload],[data-event-remove]').forEach(el=>el.disabled=on);}
 function updatePreview(form){form.querySelector("[data-event-preview]").innerHTML=imagePreview({image_url:form.elements.image_url.value,image_kind:form.elements.image_kind.value});}
 function resetCredit(form){for(const k of ["image_credit","image_source","image_license_url"])form.elements[k].value="";form.elements.image_kind.value="event";}
 box.addEventListener("change",async ev=>{
  const input=ev.target,form=input.closest("form[data-event-id]");
  if(!form||busy)return;
  if(input.name==="image_url"||input.name==="image_kind"){updatePreview(form);return;}
  if(!input.hasAttribute("data-event-upload")||!input.files?.[0])return;
  const status=form.querySelector("[data-event-upload-status]"),file=input.files[0];
  lock(true);
  try{
   if(file.size>3*1024*1024)throw Error("Image exceeds 3 MB");
   status.textContent="Uploading image…";
   const media=await request("/media",{method:"POST",body:file,type:checkedImageType(file)});
   if(!/^\/api\/v1\/media\/[a-f0-9]{32}$/.test(media.url))throw Error("Invalid upload response");
   if(!form.isConnected)return;
   form.elements.image_url.value=media.url;resetCredit(form);updatePreview(form);
   status.textContent="Image uploaded. Save event to publish the cover.";
  }catch(e){status.textContent=e.message;}
  finally{input.value="";lock(false);}
 });
 box.addEventListener("click",ev=>{
  const button=ev.target.closest("[data-event-remove]");if(!button||busy)return;
  const form=button.closest("form");form.elements.image_url.value="";resetCredit(form);updatePreview(form);
  form.querySelector("[data-event-upload-status]").textContent="Image removed. Save event to apply.";
 });
 box.addEventListener("submit",async ev=>{
  const f=ev.target;ev.preventDefault();if(busy)return;
  const status=f.querySelector("[data-event-form-status]")||box.querySelector("[data-event-status]"),values=Object.fromEntries(new FormData(f));let next={...cfg,events:cfg.events.map(x=>({...x}))};
  if(f.id==="event-section")next.enabled=f.elements.enabled.checked;
  else if(f.hasAttribute("data-event-id")){
   const id=f.dataset.eventId;
   if(ev.submitter?.value==="delete"){if(!confirm("Delete this event? Its public page will no longer be available."))return;next.events=next.events.filter(x=>x.id!==id);}
   else{const entry={...values,id:id||newId(values.title,values.start_date,next.events),enabled:f.elements.enabled.checked};if(entry.end_date<entry.start_date){status.textContent="End date cannot be before start date.";return;}next.events=id?next.events.map(x=>x.id===id?entry:x):[...next.events,entry];}
  }else return;
  lock(true);status.textContent="Saving…";
  try{await request("/admin/events",{method:"PUT",data:next});await refresh();const saved=root.querySelector("[data-event-status]");if(saved)saved.textContent="Event settings saved successfully.";}
  catch(e){status.textContent=e.message;}
  finally{lock(false);}
 });
}
