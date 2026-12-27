import {request} from "../live/client.mjs";
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export async function adsterraView(){
 const v=await request("/admin/adsterra");
 const slots=[["native","Native banner · 33138007"],["mobile","320×50 · 33138489"],["rectangle","300×250 · 33138490"],["desktop","728×90 · 33138491"]];
 return '<section class="panel"><h1>Adsterra network</h1><p>Paste official banner snippets only. No popunder, social bar or redirects. Ads require visitor opt-in and run in isolated frames; verify provider compatibility before activation.</p><form id="adsterra-config"><div class="fields">'+[["enabled","Enable network"],["home","Homepage responsive banner"],["destination","Destination rectangle"],["articles","Travel article native banner"]].map(([k,l])=>'<label><input type="checkbox" name="'+k+'" '+(v[k]?"checked":"")+'>'+l+'</label>').join("")+slots.map(([k,l])=>'<label>'+l+'<textarea name="'+k+'" rows="6" maxlength="12000">'+esc(v.codes?.[k])+'</textarea></label>').join("")+'<label>Administrator password<input type="password" name="password" required autocomplete="current-password"></label></div><button class="btn" type="submit">Save configuration</button><p role="status" id="adsterra-status"></p></form></section>';
}
export function bindAdsterra(root){
 const f=root.querySelector("#adsterra-config");if(!f)return;
 f.onsubmit=async e=>{e.preventDefault();const b=f.querySelector("button"),s=f.querySelector("#adsterra-status");b.disabled=true;try{const data={codes:{},password:f.elements.password.value};for(const k of ["enabled","home","destination","articles"])data[k]=f.elements[k].checked;for(const k of ["native","mobile","rectangle","desktop"])data.codes[k]=f.elements[k].value;await request("/admin/adsterra",{method:"PUT",data});s.textContent="Configuration saved.";}catch(e){s.textContent=e.message;}finally{f.elements.password.value="";b.disabled=false;}};
}
