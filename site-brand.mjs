const E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export function logoURL(v){
 if(v==="/api/v1/site-logo")return v;
 try{const u=new URL(v);return u.protocol==="https:"&&u.hostname&&!u.username&&!u.password&&!/[\s<>"']/.test(v)?v:"";}catch{return "";}
}
export function siteBrand(site={},fallback="./assets/mark.svg",subtitle="दिल से घूमो"){
 const name=site.name||"MPGhoomo",logo=logoURL(site.logo);
 return logo?'<img class="site-custom-logo" src="'+E(logo)+'" alt="'+E(name)+'" width="180" height="44">':'<img src="'+E(fallback)+'" alt="" width="39" height="39"><span>'+E(name)+'<b>.</b><small>'+E(subtitle)+'</small></span>';
}
export function supportLinks(site={}){
 const phone=v=>/^\+91[6-9]\d{9}$/.test(v||"")?v:"",p=phone(site.contact_phone),w=phone(site.contact_whatsapp);
 return (p?'<a href="tel:'+E(p)+'">Call '+E(p)+'</a>':"")+(w?'<a href="https://wa.me/'+E(w.slice(1))+'" target="_blank" rel="noopener noreferrer">WhatsApp '+E(w)+'</a>':"");
}
