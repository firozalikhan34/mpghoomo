import {request} from "../live/client.mjs";
const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const field=(name,label,v,type="text",max=200)=>'<label>'+label+'<input type="'+type+'" name="'+name+'" value="'+E(v)+'" maxlength="'+max+'" required></label>';
function eventForm(e={}){
 return '<form data-event-id="'+E(e.id||"")+'"><div class="fields">'+field("title","Event name",e.title,"text",160)+field("location","Location / venue",e.location)+field("start_date","Start date",e.start_date,"date")+field("end_date","End date",e.end_date,"date")+field("source_url","Official source URL",e.source_url,"url",800)+'</div><label>Description<textarea name="description" required maxlength="1200" rows="4">'+E(e.description)+'</textarea></label><label class="check-field"><input type="checkbox" name="enabled" '+(e.enabled!==false?"checked":"")+'> Show this event on homepage</label><div class="actions"><button class="btn primary" type="submit">'+(e.id?"Save event":"Add event")+'</button>'+(e.id?'<button class="btn" type="submit" value="delete" formnovalidate>Delete event</button>':"")+'</div></form>';
}
export function eventAdminView(cfg){
 return '<div id="event-admin"><section class="panel"><h2>Homepage event section</h2><form id="event-section"><label class="check-field"><input type="checkbox" name="enabled" '+(cfg.enabled?"checked":"")+'> Enable events & festivals section</label><p>Turning this off hides every event without deleting them. Ended events are automatically hidden after their final day (IST).</p><button class="btn primary" type="submit">Save section settings</button></form><p data-event-status role="status"></p></section><section class="panel"><h2>Add event</h2>'+eventForm()+'</section><section class="panel"><h2>Existing events ('+cfg.events.length+')</h2>'+cfg.events.map(e=>'<details><summary><strong>'+E(e.title)+'</strong> · '+E(e.start_date)+' – '+E(e.end_date)+' · '+(e.enabled?"Enabled":"Disabled")+'</summary>'+eventForm(e)+'</details>').join("")+'</section></div>';
}
export function bindEventAdmin(root,cfg,refresh){
 const box=root.querySelector("#event-admin");let busy=false;
 box.addEventListener("submit",async ev=>{
  const f=ev.target;ev.preventDefault();if(busy)return;
  const status=box.querySelector("[data-event-status]"),values=Object.fromEntries(new FormData(f));let next={...cfg,events:cfg.events.map(x=>({...x}))};
  if(f.id==="event-section")next.enabled=f.elements.enabled.checked;
  else if(f.hasAttribute("data-event-id")){
   const id=f.dataset.eventId;
   if(ev.submitter?.value==="delete"){if(!confirm("Delete this event?"))return;next.events=next.events.filter(x=>x.id!==id);}
   else{const entry={...values,id:id||crypto.randomUUID(),enabled:f.elements.enabled.checked};if(entry.end_date<entry.start_date){status.textContent="End date cannot be before start date.";return;}next.events=id?next.events.map(x=>x.id===id?entry:x):[...next.events,entry];}
  }else return;
  busy=true;const buttons=[...box.querySelectorAll('button[type="submit"]')];buttons.forEach(b=>b.disabled=true);status.textContent="Saving…";
  try{await request("/admin/events",{method:"PUT",data:next});await refresh();}
  catch(e){status.textContent=e.message;buttons.forEach(b=>b.disabled=false);busy=false;}
 });
}
