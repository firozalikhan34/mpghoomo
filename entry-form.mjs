// Shared traveler/admin place fields. Escape all contributor-provided values.
import {districts,categories} from "./entry-fields.mjs";
export const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const options=(values,selected)=>'<option value="">Select</option>'+values.map(v=>'<option value="'+E(v)+'"'+(v===selected?' selected':'')+'>'+E(v)+'</option>').join("");
const input=(d,k,label,attrs="",optional=false)=>'<label>'+E(label)+'<input name="'+k+'" value="'+E(d[k])+'" '+attrs+(optional?"":" required")+'></label>';
const textarea=(d,k,label,attrs="",optional=false)=>'<label>'+E(label)+'<textarea name="'+k+'" '+attrs+(optional?"":" required")+'>'+E(d[k])+'</textarea></label>';
export function placeFields(d={},review=false){
 return '<div class="entry-grid">'+input(d,"title","Place name *",'maxlength="160" minlength="2"')+input(d,"hindi","Name in Hindi (optional)",'maxlength="160"',true)+
 input(d,"city","City / village / town *",'maxlength="100" minlength="2"')+'<label>District *<select name="district" required>'+options(districts,d.district)+'</select></label>'+
 '<label>Tourism category *<select name="category" required>'+options(categories,d.category)+'</select></label>'+input(d,"location","Landmark / approach address *",'maxlength="300" minlength="3"')+
 input(d,"latitude","Latitude *",'type="number" step="any" min="21" max="27" placeholder="22.15156"')+input(d,"longitude","Longitude *",'type="number" step="any" min="74" max="83" placeholder="77.06253"')+'</div>'+
 '<div class="entry-location-tools">'+(!review?'<button type="button" class="l-outline" data-entry-gps>Use current location</button>':"")+'<a class="entry-map-link" data-entry-map href="https://www.openstreetmap.org/" target="_blank" rel="noopener noreferrer">Check pin on map ↗</a><small data-entry-location role="status">Enter the tourist place coordinates, not your home address. You can enter them manually.</small></div>'+
 textarea(d,"description","What makes this place special? *",'rows="5" minlength="30" maxlength="1500" placeholder="Describe what you personally saw, what visitors can explore, and the local story."')+
 textarea(d,"visit_tip","How to reach, best time & visitor tips (optional)",'rows="3" maxlength="800"',true)+
 input(d,"source",review?"Supporting source / reviewed map URL *":"Supporting website or map link (optional)",'type="url" maxlength="800" placeholder="https://..."',!review);
}
export function readPlace(form){
 const v=k=>String(form.elements[k].value||"").trim();
 const lat=v("latitude"),lon=v("longitude");
 if(!lat||!lon)throw Error("Enter both coordinates.");
 return Object.fromEntries(["title","hindi","city","district","category","location","description","visit_tip","source"].map(k=>[k,v(k)]).concat([["latitude",Number(lat)],["longitude",Number(lon)]]));
}
export function mapLink(form){
 const a=form.elements.latitude.value,b=form.elements.longitude.value,lat=Number(a),lon=Number(b);
 return a&&b&&Number.isFinite(lat)&&Number.isFinite(lon)&&lat>=21&&lat<=27&&lon>=74&&lon<=83?'https://www.openstreetmap.org/?mlat='+lat+'&mlon='+lon+'#map=16/'+lat+'/'+lon:"https://www.openstreetmap.org/";
}
export function bindMap(form){
 const update=()=>{const a=form.querySelector("[data-entry-map]");if(a)a.href=mapLink(form);};
 form.elements.latitude.addEventListener("input",update);form.elements.longitude.addEventListener("input",update);update();
}
