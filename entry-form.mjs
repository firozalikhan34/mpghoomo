// Shared traveler/admin place fields. Escape all contributor-provided values.
import {districts,categories} from "./entry-fields.mjs";
import {googleSearch,placeQuery} from "./map-links.mjs";
export const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const options=(values,selected)=>'<option value="">Select</option>'+values.map(v=>'<option value="'+E(v)+'"'+(v===selected?' selected':'')+'>'+E(v)+'</option>').join("");
const input=(d,k,label,attrs="",optional=false)=>'<label>'+E(label)+'<input name="'+k+'" value="'+E(d[k])+'" '+attrs+(optional?"":" required")+'></label>';
const textarea=(d,k,label,attrs="",optional=false)=>'<label>'+E(label)+'<textarea name="'+k+'" '+attrs+(optional?"":" required")+'>'+E(d[k])+'</textarea></label>';
export function placeFields(d={},review=false){
 return '<div class="entry-grid">'+input(d,"title","Place name *",'maxlength="160" minlength="2"')+input(d,"hindi","Name in Hindi (optional)",'maxlength="160"',true)+
 input(d,"city","City / village / town *",'maxlength="100" minlength="2"')+'<label>District *<select name="district" required>'+options(districts,d.district)+'</select></label>'+
 '<label>Tourism category *<select name="category" required>'+options(categories,d.category)+'</select></label>'+input(d,"location","Landmark / approach address *",'maxlength="300" minlength="3"')+
 input(d,"latitude","Latitude (optional)",'type="number" step="any" min="21" max="27" placeholder="22.15156"',true)+input(d,"longitude","Longitude (optional)",'type="number" step="any" min="74" max="83" placeholder="77.06253"',true)+'</div>'+
 '<div class="entry-location-tools">'+(!review?'<button type="button" class="l-outline" data-entry-gps>Use current location</button>':"")+'<a class="entry-map-link" data-entry-map href="https://www.google.com/maps/search/?api=1&amp;query=Madhya%20Pradesh%2C%20India" target="_blank" rel="noopener noreferrer">Find place on Google Maps ↗</a><a class="entry-map-link" data-entry-pin hidden target="_blank" rel="noopener noreferrer">Check pin on Google Maps ↗</a><button type="button" class="l-outline" data-entry-clear-pin hidden>Clear coordinates</button><small data-entry-location role="status">Coordinates are optional. Search by place name on Google Maps, or leave both fields empty. You can paste a Google Maps share link below.</small></div>'+
 textarea(d,"description","What makes this place special? *",'rows="5" minlength="30" maxlength="1500" placeholder="Describe what you personally saw, what visitors can explore, and the local story."')+
 textarea(d,"visit_tip","How to reach, best time & visitor tips (optional)",'rows="3" maxlength="800"',true)+
 input(d,"source",review?"Supporting source / reviewed map URL *":"Supporting website or Google Maps link (optional)",'type="url" maxlength="800" placeholder="https://..."',!review);
}
function value(form,k){return String(form.elements[k]?.value??"").trim();}
function readPin(form){
 const a=value(form,"latitude"),b=value(form,"longitude");
 if(!a&&!b)return null;
 if(!a||!b)throw Error("Enter both coordinates or leave both empty.");
 const lat=Number(a),lon=Number(b);
 if(!Number.isFinite(lat)||!Number.isFinite(lon)||lat<21||lat>27||lon<74||lon>83)throw Error("Check the Madhya Pradesh coordinates, or clear both fields.");
 return [lat,lon];
}
export function readPlace(form){
 const pin=readPin(form);
 return Object.fromEntries(["title","hindi","city","district","category","location","description","visit_tip","source"].map(k=>[k,value(form,k)]).concat([["latitude",pin?.[0]??null],["longitude",pin?.[1]??null]]));
}
export function mapLink(form){
 return googleSearch(placeQuery(Object.fromEntries(["title","city","district","location"].map(k=>[k,value(form,k)]))));
}
export function pinLink(form){
 try{const pin=readPin(form);return pin?googleSearch(pin.join(",")):"";}catch{return "";}
}
export function bindMap(form){
 const update=()=>{
  const a=form.querySelector("[data-entry-map]"),pin=form.querySelector("[data-entry-pin]"),clear=form.querySelector("[data-entry-clear-pin]");
  if(a)a.href=mapLink(form);
  if(pin){const url=pinLink(form);pin.hidden=!url;if(url)pin.href=url;else pin.removeAttribute("href");}
  if(clear)clear.hidden=!value(form,"latitude")&&!value(form,"longitude");
 };
 for(const name of ["title","city","district","location","latitude","longitude"]){
  form.elements[name]?.addEventListener("input",update);form.elements[name]?.addEventListener("change",update);
 }
 form.querySelector("[data-entry-clear-pin]")?.addEventListener("click",()=>{
  form.elements.latitude.value="";form.elements.longitude.value="";
  const s=form.querySelector("[data-entry-location]");if(s)s.textContent="Coordinates cleared. You can submit without a pin.";update();
 });
 update();
}
