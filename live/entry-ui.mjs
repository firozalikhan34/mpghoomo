import {IMAGE_ACCEPT,isImageUpload,normalizedImageBlob} from "../image-upload.mjs";
import {request} from "./client.mjs";
import {E,placeFields,readPlace,bindMap} from "../entry-form.mjs";
const steps='<div class="entry-steps"><span><b>01</b> Share a place</span><span><b>02</b> Editorial verification</span><span><b>03</b> Get published</span></div>';
const day=()=>{const d=new Date();return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,10);};
function history(rows){return '<section class="l-panel entry-history"><h2>My submitted places</h2>'+(rows.length?rows.map(r=>'<article class="entry-status-card"><div><h3>'+E(r.title)+'</h3><p>'+E(r.district)+' · '+new Date(r.created*1000).toLocaleDateString("en-IN")+'</p><small>Reference: '+E(r.id)+'</small></div><div><span class="entry-status entry-status-'+E(r.status)+'">'+E(({review:"Pending verification",published:"Published",accepted:"Accepted for research",rejected:"Not approved"})[r.status]||r.status)+'</span><p>'+E(r.note||"Awaiting editorial review")+'</p>'+(r.published_id?'<a class="l-link" href="../#place/'+E(r.published_id)+'">View your live destination →</a>':"")+'</div></article>').join(""):'<p>No submissions yet. Be the first to tell us about a place you discovered.</p>')+'</section>';}
export async function entryPage(user){
 const hero='<section class="entry-hero"><div><p class="l-kicker">THE PEOPLE’S TOURISM MAP · अपनी खोज, अपनी पहचान</p><h1>Found a hidden gem?<br><em>Let Madhya Pradesh discover it.</em></h1><p>Submit a real place you have personally explored. Your entry and photographs go to our editorial team first. Once approved, your discovery becomes part of MPGhoomo.</p>'+steps+'</div><div class="entry-hero-art" aria-hidden="true"><span>✦</span><strong>म.प्र.</strong><small>DISCOVER · SHARE · INSPIRE</small></div></section>';
 const rows=user?await request("/suggestions"):[];
 return hero+'<form id="l-place-entry" class="entry-form"><section class="l-panel"><p class="l-kicker">01 · PLACE DETAILS</p><h2>Tell us about your discovery</h2><p class="l-small">Fields marked * are required. Search the <a href="../#explore" target="_blank" rel="noopener">existing destination catalog</a> first.</p>'+placeFields()+'<label>Date you visited *<input type="date" name="visited_on" max="'+day()+'" required></label></section>'+
 '<section class="l-panel"><p class="l-kicker">02 · PHOTOGRAPHS</p><h2>Show us the real place</h2><p>Upload 1–5 original photographs that you took yourself or have permission to share. The first approved photo can be used as a cover. Do not upload private documents, identifiable people without permission, or photos of other places.</p><label class="entry-upload">Choose photos *<input name="photos" type="file" accept="'+IMAGE_ACCEPT+'" multiple required><small>JPG, PNG, WebP, AVIF or JFIF · up to 20 MB each before automatic compression</small></label><div class="entry-thumbs" data-entry-previews aria-live="polite"></div></section>'+
 '<section class="l-panel"><p class="l-kicker">03 · ABOUT YOU</p><h2>Your contact details</h2><p>Only authorized staff can view these details for verification. They are not included in the public listing. Mobile number is self-reported, not OTP verified.</p><div class="entry-grid"><label>Your name *<input name="contact_name" autocomplete="name" maxlength="100" minlength="2" value="'+E(user?.name||"")+'" required></label><label>Email address *<input name="contact_email" type="email" autocomplete="email" maxlength="254" value="'+E(user?.email||"")+'" required></label><label>Indian mobile number *<input name="contact_phone" type="tel" inputmode="tel" autocomplete="tel" maxlength="20" placeholder="+91 9876543210" required></label><label>Public photo credit (optional)<input name="public_credit" maxlength="100" placeholder="Display name or leave blank"></label></div><p class="l-small">Leave public credit blank to display “MPGhoomo community contributor”. Do not enter your mobile or email here.</p></section>'+
 '<section class="l-panel entry-confirm"><p class="l-kicker">04 · BEFORE YOU SUBMIT</p><h2>Confirm your contribution</h2><label class="l-check"><input name="firsthand" type="checkbox" required> I have personally visited this publicly accessible place and my details are accurate to the best of my knowledge.</label><label class="l-check"><input name="rights" type="checkbox" required> I own these photos or have the rights holder’s permission, and grant MPGhoomo non-exclusive permission to display, resize and publish the selected images and my place information with the chosen photo credit. Copyright remains with its owner.</label><label class="l-check"><input name="privacy" type="checkbox" required> I have read the <a href="../privacy.html" target="_blank" rel="noopener">Privacy Policy</a> and <a href="../terms.html" target="_blank" rel="noopener">Terms</a>, and consent to my contact details being used privately for verification. Published approved content may remain after account deletion; I may request removal through Contact.</label>'+(user?"":'<div class="entry-account"><label class="l-check"><input type="checkbox" name="create_account" checked> Also create a free traveler account</label><p class="l-small">Optional. New accounts use your name and email above. If account creation is unavailable because the email is already in use, your place will still be submitted as a guest. You can uncheck this to submit without registering.</p><fieldset data-entry-account><label>Create password *<input name="account_password" type="password" autocomplete="new-password" minlength="12" maxlength="128" required></label><label class="l-check"><input name="account_policy" type="checkbox" value="2026-12-21" required> I am 18 or older, accept the <a href="../terms.html" target="_blank" rel="noopener">Terms and Conditions</a> and have read the <a href="../privacy.html" target="_blank" rel="noopener">Privacy Policy</a>.</label></fieldset></div>')+'<p id="entry-submit-status" role="status" aria-live="polite"></p><button class="l-btn" type="submit">Submit entry for verification →</button><p class="l-small">No automatic publication. Signed-in contributors can track review decisions in their account.</p></section></form>'+(user?history(rows):"");
}
function localStatus(form,text){const s=form.querySelector("#entry-submit-status");if(s)s.textContent=text;}
export function bindEntry(form){
 if(!form)return;
 bindMap(form);
 const opt=form.elements.create_account,account=form.querySelector("[data-entry-account]");
 if(opt&&account){const sync=()=>{account.hidden=!opt.checked;account.disabled=!opt.checked;if(!opt.checked){form.elements.account_password.value="";form.elements.account_policy.checked=false;}};opt.addEventListener("change",sync);sync();}
 const location=form.querySelector("[data-entry-location]"),gps=form.querySelector("[data-entry-gps]");
 gps.onclick=()=>{
  if(!navigator.geolocation){location.textContent="GPS unavailable. Search on Google Maps or leave coordinates empty.";return;}
  gps.disabled=true;location.textContent="Getting the device location…";
  navigator.geolocation.getCurrentPosition(p=>{
   if(!form.isConnected)return;
   gps.disabled=false;
   const c=p.coords;
   if(!Number.isFinite(c.accuracy)||c.accuracy>5000||!Number.isFinite(c.latitude)||!Number.isFinite(c.longitude)||c.latitude<21||c.latitude>27||c.longitude<74||c.longitude>83){location.textContent="Device location is too imprecise. Search on Google Maps or leave coordinates empty.";return;}
   form.elements.latitude.value=c.latitude.toFixed(6);form.elements.longitude.value=c.longitude.toFixed(6);
   form.elements.latitude.dispatchEvent(new Event("input"));location.textContent="GPS accuracy ~"+Math.round(c.accuracy)+" m. Check this is the place you explored, not your current home.";
  },()=>{if(form.isConnected){gps.disabled=false;location.textContent="Location unavailable or denied. Search on Google Maps or leave coordinates empty.";}},
  {enableHighAccuracy:true,timeout:15000,maximumAge:0});
 };
 form.elements.photos.onchange=()=>{
  const host=form.querySelector("[data-entry-previews]"),files=[...form.elements.photos.files];host.replaceChildren();
  if(files.length>5||files.some(f=>!isImageUpload(f)||f.size>20*1024*1024||!f.size)){form.elements.photos.value="";host.textContent="Select 1–5 JPG, PNG, WebP, AVIF or JFIF photos, each under 20 MB.";return;}
  for(const [i,file] of files.entries()){
   const card=document.createElement("figure"),img=document.createElement("img"),cap=document.createElement("figcaption"),url=URL.createObjectURL(normalizedImageBlob(file));
   img.onload=img.onerror=()=>URL.revokeObjectURL(url);img.alt="Selected photograph "+(i+1);img.src=url;cap.textContent="Photo "+(i+1)+(i===0?" · Suggested cover":"");card.append(img,cap);host.append(card);
  }
 };
}
async function decode(file){
 if(typeof createImageBitmap==="function")try{return await createImageBitmap(normalizedImageBlob(file));}catch{}
 const url=URL.createObjectURL(normalizedImageBlob(file)),im=new Image();
 try{im.src=url;await im.decode();return im;}finally{URL.revokeObjectURL(url);}
}
function asBase64(blob){return new Promise((resolve,reject)=>{const r=new FileReader();r.onerror=()=>reject(Error("Could not read photograph"));r.onload=()=>resolve(String(r.result).split(",")[1]);r.readAsDataURL(blob);});}
export async function compressPhoto(file){
 if(!isImageUpload(file)||file.size>20*1024*1024)throw Error("Choose a JPG, PNG, WebP, AVIF or JFIF image under 20 MB.");
 const im=await decode(file);try{
  if(Math.min(im.width,im.height)<200)throw Error("Use a clearer photograph (at least 200 pixels on each side).");
  const canvas=document.createElement("canvas"),ctx=canvas.getContext("2d");
  if(!ctx)throw Error("Image processing unavailable.");
  for(const size of [1440,1100,850]){
   const scale=Math.min(1,size/Math.max(im.width,im.height));canvas.width=Math.round(im.width*scale);canvas.height=Math.round(im.height*scale);
   ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(im,0,0,canvas.width,canvas.height);
   for(const quality of [.86,.74,.6]){
    const blob=await new Promise(r=>canvas.toBlob(r,"image/jpeg",quality));
    if(blob&&blob.size<=500000)return asBase64(blob);
   }
  }
  throw Error("Photo cannot be compressed. Choose a smaller photo.");
 }finally{im.close?.();}
}
export async function submitEntry(form){
 const files=[...form.elements.photos.files];if(!files.length||files.length>5)throw Error("Upload 1–5 photographs.");
 const place=readPlace(form),v=k=>form.elements[k].value.trim(),photos=[];
 try{
  for(const [i,file] of files.entries()){localStatus(form,"Preparing photo "+(i+1)+" of "+files.length+"…");photos.push(await compressPhoto(file));}
  localStatus(form,"Sending your entry for review…");
  const r=await request("/entries",{method:"POST",data:{place,visited_on:v("visited_on"),contact_name:v("contact_name"),contact_email:v("contact_email"),contact_phone:v("contact_phone"),public_credit:v("public_credit"),firsthand:form.elements.firsthand.checked,rights:form.elements.rights.checked,privacy:form.elements.privacy.checked,photos,create_account:form.elements.create_account?.checked===true,...(form.elements.create_account?.checked?{password:form.elements.account_password.value,policy_version:form.elements.account_policy.checked?form.elements.account_policy.value:""}:{})}});
  localStatus(form,"Submitted. Reference: "+r.id);return r;
 }catch(e){localStatus(form,e.message);throw e;}
}
