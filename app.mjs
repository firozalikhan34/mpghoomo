import {installLanguage,refreshLanguage} from "./i18n.mjs";
import {loadCatalog,liveCatalog} from "./catalog-state.mjs";
import {LIVE_MODE,liveRoute} from "./live-mode.mjs";
import {loadWorkspace,saveWorkspace,freshWorkspace,clearWorkspace} from "./creator-store.mjs";
import {renderStudioOverview,renderPortfolio,renderContent,renderCreatorCollabs,initCreatorStudio} from "./creator.mjs";
import {renderPublic,cleanupPublic,isPublicRoute} from "./discovery.mjs";

import {makeProfile,initials,creativeBrief,normalizeRoute} from "./core.mjs";

const app=document.querySelector("#app");
const KEY="mpghoomo.creator.preview.v1";
const districts=["Agar Malwa","Alirajpur","Anuppur","Ashoknagar","Balaghat","Barwani","Betul","Bhind","Bhopal","Burhanpur","Chhatarpur","Chhindwara","Damoh","Datia","Dewas","Dhar","Dindori","Guna","Gwalior","Harda","Indore","Jabalpur","Jhabua","Katni","Khandwa","Khargone","Maihar","Mandla","Mandsaur","Mauganj","Morena","Narmadapuram","Narsinghpur","Neemuch","Niwari","Pandhurna","Panna","Raisen","Rajgarh","Ratlam","Rewa","Sagar","Satna","Sehore","Seoni","Shahdol","Shajapur","Sheopur","Shivpuri","Sidhi","Singrauli","Tikamgarh","Ujjain","Umaria","Vidisha","Outside MP"];
const styles=[["Visual storyteller","camera"],["Travel vlogger","video"],["Culture & heritage","landmark"],["Nature explorer","mountain"],["Local discovery","pin"]];
const paths={
  arrow:'<path d="M5 12h14m-6-6 6 6-6 6"/>',back:'<path d="M19 12H5m6 6-6-6 6-6"/>',camera:'<path d="M4 7h4l2-3h4l2 3h4a2 2 0 0 1 2 2v10H2V9a2 2 0 0 1 2-2Z"/><circle cx="12" cy="13" r="3.5"/>',video:'<rect x="3" y="5" width="13" height="14" rx="2"/><path d="m16 10 5-3v10l-5-3"/>',landmark:'<path d="m3 8 9-5 9 5M4 10h16M6 10v8m6-8v8m6-8v8M3 21h18"/>',mountain:'<path d="m2 20 7-14 5 9 3-5 5 10H2Zm5-10 2 2 2-2"/>',pin:'<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',spark:'<path d="m12 2 2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4L12 2Zm7 0v5m-2.5-2.5h5"/>',grid:'<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',user:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-3a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v3"/>',logout:'<path d="M10 17H5V5h5m3 3 5 4-5 4m-4-4h9"/>',check:'<path d="m5 12 4 4L19 6"/>',circle:'<circle cx="12" cy="12" r="8"/>',book:'<path d="M5 3h13a2 2 0 0 1 2 2v15H6a3 3 0 1 1 0-6h14M5 3v11m4-7h7"/>',close:'<path d="m6 6 12 12M6 18 18 6"/>',edit:'<path d="m15 5 4 4M4 20l1-5L16 4a2 2 0 0 1 4 4L9 19l-5 1Z"/>',link:'<path d="m10 13 4-4m-6 7-1 1a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m2 1 1-1a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0"/>'
};
const icon=(n)=>'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">'+(paths[n]||paths.spark)+'</svg>';
const esc=(v)=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function restore(){try{const raw=sessionStorage.getItem(KEY);if(raw)return makeProfile(JSON.parse(raw));}catch{}return null;}
let profile=restore(),signedIn=!!profile,step=0,draft={name:"",email:"",district:"",style:"",social:""};
const demo={name:"Ananya Explorer",email:"creator@example.com",district:"Khargone",style:"Visual storyteller",social:""};
function save(p){profile=makeProfile(p);signedIn=true;try{sessionStorage.setItem(KEY,JSON.stringify(profile));}catch{}}
function go(route){const hash="#"+route;if(location.hash===hash)render();else location.hash=hash;}
function signout(){clearWorkspace();profile=null;signedIn=false;draft={name:"",email:"",district:"",style:"",social:""};step=0;try{sessionStorage.removeItem(KEY)}catch{}go("home");}
const brand=()=>'<a class="brand" href="#home" aria-label="MPGhoomo home"><img src="./assets/mark.svg" width="41" height="41" alt=""><span><strong>MPGhoomo<span style="color:#c59a59">.</span></strong><small>Creator Studio</small></span></a>';
function scene(){return '<aside class="auth-scene"><div class="orbit" aria-hidden="true"><i></i></div><div class="scene-head">'+brand()+'<span class="badge"><span class="dot"></span> Made for MP</span></div><div class="scene-copy"><p class="eyebrow">For the curious · For the storytellers</p><h1>The heart of India.<br><em>Through your lens.</em></h1><p class="hindi" lang="hi">मध्य प्रदेश की कहानी, आपकी नज़रों से।</p><p>From the quiet banks of the Narmada to the wild hills of Satpura — every local story deserves to be seen.</p></div><div class="scene-foot"><span>01 / The Narmada journal</span><strong>Explore. Create. Belong.</strong></div></aside>';}
function authShell(content,login){app.innerHTML='<div class="auth-shell">'+scene()+'<main id="main" class="auth-work"><div class="auth-top"><a class="eyebrow" href="#home">← Explore MPGhoomo</a><span class="switch">'+(login?'New here? <a href="#register">Join the journey</a>':'Already a creator? <a href="#login">Sign in</a>')+'</span></div><section class="auth-inner">'+content+'</section><footer class="auth-foot"><span>© MPGhoomo · Creator UI preview</span><span>Inspired by the heart of India</span></footer></main></div>';}
function districtOptions(selected){return '<option value="">Select your district</option>'+districts.map(d=>'<option value="'+esc(d)+'"'+(d===selected?' selected':'')+'>'+esc(d)+'</option>').join("");}
function styleOptions(selected){return '<option value="">Select your creative direction</option>'+styles.map(([s])=>'<option value="'+esc(s)+'"'+(s===selected?' selected':'')+'>'+esc(s)+'</option>').join("");}
function journey(){return '<div class="journey" aria-label="Registration progress">'+["Identity","Direction","Review"].map((s,i)=>(i?'<span class="journey-line" aria-hidden="true"></span>':'')+'<div class="journey-step '+(i===step?'active':i<step?'done':'')+'"'+(i===step?' aria-current="step"':'')+'><b>'+(i<step?icon("check"):i+1)+'</b><span>'+s+'</span></div>').join("")+'</div>';}
function renderRegister(){
  const panels=[
    '<h3 class="form-title">Let’s get to know you</h3><p class="form-sub">Start with the basics. Use test details for this preview.</p><div class="field"><label for="name">Creator name</label><input id="name" name="name" autocomplete="name" maxlength="70" required placeholder="Your name or creator name" value="'+esc(draft.name)+'"></div><div class="field"><label for="email">Email address</label><input id="email" name="email" type="email" autocomplete="off" maxlength="120" required placeholder="creator@example.com" value="'+esc(draft.email)+'"></div><div class="field"><label for="district">Your home district</label><select id="district" name="district" required>'+districtOptions(draft.district)+'</select></div>',
    '<h3 class="form-title">What kind of stories do you tell?</h3><p class="form-sub">Choose a creative direction. You can change it later.</p><div class="style-grid" role="group" aria-label="Creative direction">'+styles.map(([s,i])=>'<label class="style-option">'+icon(i)+'<input type="radio" name="style" value="'+esc(s)+'" required'+(draft.style===s?' checked':'')+'><span>'+esc(s)+'</span></label>').join("")+'</div><div class="field"><label for="social">Public social profile <span class="muted">(optional)</span></label><input id="social" name="social" type="url" maxlength="240" placeholder="https://…" value="'+esc(draft.social)+'"><small>Instagram, YouTube, Facebook or your public portfolio.</small></div>',
    '<h3 class="form-title">Your creator identity</h3><p class="form-sub">Review your details before entering the studio.</p><dl class="form-summary"><dt>Creator name</dt><dd>'+esc(draft.name)+'</dd><dt>Home district</dt><dd>'+esc(draft.district)+'</dd><dt>Creative direction</dt><dd>'+esc(draft.style)+'</dd><dt>Email</dt><dd>'+esc(draft.email)+'</dd><dt>Social profile</dt><dd>'+esc(draft.social||"Not added")+'</dd></dl>'
  ];
  authShell('<span class="eyebrow muted">Your journey starts here</span><h2>Make MP<br>your canvas.</h2><p>Join a new generation of creators, explorers and local voices.</p>'+journey()+'<form id="register-form" novalidate class="panel-enter">'+panels[step]+'<div class="form-error" id="form-error" role="alert"></div><div class="form-actions">'+(step?'<button class="btn btn-outline" id="back" type="button">'+icon("back")+' Back</button>':'')+'<button class="btn btn-primary" type="submit">'+(step===2?'Enter creator studio':'Continue')+icon("arrow")+'</button></div></form><div class="demo-line"><button class="btn btn-text" data-demo type="button">Explore a sample dashboard '+icon("arrow")+'</button></div><p class="preview-note">UI testing only. No account is created, no password is collected, and demo details stay in this browser session.</p>',false);
  const form=document.querySelector("#register-form");
  function readPanel(){const data=new FormData(form);for(const [key,value] of data)draft[key]=String(value).trim();}
  form.addEventListener("input",readPanel);
  form.addEventListener("submit",e=>{
    e.preventDefault();readPanel();
    if(!form.reportValidity())return;
    const error=document.querySelector("#form-error");error.textContent="";
    if(step===0){
      if(!draft.name.trim()||!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(draft.email)||!draft.district){error.textContent="Please enter a name, valid email and home district.";return;}
    }
    if(step===1){
      if(!draft.style){error.textContent="Choose a creative direction.";return;}
      try{makeProfile(draft)}catch(e){error.textContent=e.message;return;}
    }
    if(step<2){step++;renderRegister();focusPanel();return;}
    try{save(draft);draft={name:"",email:"",district:"",style:"",social:""};step=0;go("dashboard");}catch(e){error.textContent=e.message;}
  });
  document.querySelector("#back")?.addEventListener("click",()=>{readPanel();step--;renderRegister();focusPanel();});
  bindDemo();
}
function focusPanel(){const el=document.querySelector(".form-title");if(el){el.tabIndex=-1;el.focus({preventScroll:true});}}
function bindDemo(){document.querySelectorAll("[data-demo]").forEach(b=>b.addEventListener("click",()=>{save(demo);go("dashboard");}));}
function renderLogin(){
  authShell('<span class="eyebrow muted">Welcome back, explorer</span><h2>Back to your<br>creative journey.</h2><p>Enter a sample email to experience the creator dashboard.</p><form id="login-form" style="margin-top:26px"><div class="field"><label for="login-email">Demo email address</label><input id="login-email" type="email" name="email" required maxlength="120" autocomplete="off" placeholder="creator@example.com" value="'+esc(profile?.email||"")+'"></div><div class="form-error" role="alert" id="login-error"></div><button type="submit" class="btn btn-primary btn-block">Open preview studio '+icon("arrow")+'</button></form><div class="demo-line"><button type="button" class="btn btn-text" data-demo>Use sample creator instead '+icon("arrow")+'</button></div><p class="preview-note">This is a frontend sign-in simulation, not authentication. No account lookup or password verification is performed.</p>',true);
  document.querySelector("#login-form").addEventListener("submit",e=>{e.preventDefault();const email=String(new FormData(e.target).get("email")).trim().toLowerCase();try{save(profile?.email===email?profile:{...demo,name:"Demo Creator",email});go("dashboard");}catch(err){document.querySelector("#login-error").textContent=err.message;}});
  bindDemo();
}
function creatorWorkspace(){let w=loadWorkspace(profile);if(!w){w=freshWorkspace(profile);saveWorkspace(w,profile);}return w;}
function studioShell(route,body){
  const nav=(key,label,ic)=>'<a class="side-link" href="#'+key+'"'+(route===key?' aria-current="page"':'')+'>'+icon(ic)+label+'</a>';
  const mobile=(key,label,ic)=>'<a href="#'+key+'"'+(route===key?' aria-current="page"':'')+'>'+icon(ic)+'<span>'+label+'</span></a>';
  app.innerHTML='<div class="studio"><aside class="sidebar">'+brand()+'<a class="side-link" href="#home">← Explore MPGhoomo</a><p class="side-label">Your workspace</p><nav class="side-nav" aria-label="Creator navigation">'+nav("dashboard","Studio overview","grid")+nav("profile","Creator identity","user")+nav("portfolio","Public portfolio","book")+nav("content","Content studio","video")+nav("collaborations","Collaborations","link")+'</nav><div class="side-bottom"><div class="side-card"><p class="eyebrow">The heart of India</p><strong>Every place has a story.</strong><p style="margin-top:9px">Yours is worth telling.</p></div><button class="btn side-signout" data-signout>'+icon("logout")+' Exit preview</button></div></aside><main id="main" class="studio-main"><header class="topbar"><div><p class="eyebrow">MPGhoomo / Creator studio</p><h1>'+(route==="profile"?"Your creator identity":route==="portfolio"?"Public portfolio":route==="content"?"Content studio":route==="collaborations"?"Creator connect":"Your creative workspace")+'</h1></div><div class="topbar-right"><span class="badge"><span class="dot"></span> UI preview</span><a href="#profile" class="avatar" aria-label="Open creator profile">'+esc(initials(profile.name))+'</a></div></header><div class="workspace">'+body+'<p class="footer-note">Creator Studio UI preview · Session-only portfolio, content and collaboration controls. No live accounts, messages, publishing, analytics or AI API.</p></div></main><nav class="mobile-nav" aria-label="Mobile creator navigation">'+mobile("dashboard","Studio","grid")+mobile("profile","Profile","user")+mobile("content","Content","video")+mobile("collaborations","Connect","link")+'<a href="#home"><span>Explore MP</span></a><button data-signout type="button">'+icon("logout")+'<span>Exit</span></button></nav></div>';
  document.querySelectorAll("[data-signout]").forEach(b=>b.addEventListener("click",signout));
}
function renderDashboard(){
  const w=creatorWorkspace();
  const first=profile.name.trim().split(/\s+/)[0];
  const pct=profile.social?100:75;
  studioShell("dashboard",'<section class="welcome-banner"><div class="welcome-copy"><p class="eyebrow"><span class="dot"></span> Creator field journal · 01</p><h2>Hello, '+esc(first)+'.<br>Go where stories live.</h2><p>Your creative home for the landscapes, people and untold stories of Madhya Pradesh.</p><a class="btn" href="#profile">'+icon("edit")+' Shape your creator identity</a></div><span class="banner-caption">Illustrated Narmada landscape</span></section><div class="dashboard-grid"><section class="surface"><div class="surface-head"><div><p class="eyebrow">01 / Your identity</p><h3>Creator passport</h3></div><a href="#profile" class="btn btn-text" aria-label="Edit profile">'+icon("edit")+'</a></div><div class="identity"><span class="avatar">'+esc(initials(profile.name))+'</span><div><h3>'+esc(profile.name)+'</h3><p>'+esc(profile.style)+'</p></div></div><div class="identity-meta"><div><p>Home district</p><strong>'+esc(profile.district)+'</strong></div><div><p>Public social profile</p><strong>'+(profile.social?'Added':'Not added')+'</strong></div></div><div class="setup-list"><div class="setup-item">'+icon("check")+'<span>Creator name and email</span></div><div class="setup-item">'+icon("check")+'<span>Home district</span></div><div class="setup-item">'+icon("check")+'<span>Creative direction</span></div><div class="setup-item">'+(profile.social?icon("check"):'<span class="pending" style="flex:none">'+icon("circle")+'</span>')+'<span>Public social profile (optional)</span></div></div><div class="progress-track" role="progressbar" aria-label="Optional profile setup" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+pct+'"><span style="width:'+pct+'%"></span></div></section><section class="surface ai-card"><div class="surface-head"><div><p class="eyebrow">02 / Creative compass</p><h3>Find your next angle.</h3></div><div class="ai-orb" aria-hidden="true">'+icon("spark")+'</div></div><span class="badge">AI concept preview</span><p>See how a future AI assistant could help you discover meaningful local stories and shape them into your own creative direction.</p><button id="brief" class="btn btn-outline" type="button">Preview creative compass '+icon("arrow")+'</button></section></div>'+renderStudioOverview(profile,w)+'<dialog id="brief-dialog" class="dialog" aria-labelledby="brief-title"><div class="dialog-header"><span class="eyebrow">Creative compass · Preview</span><button type="button" class="icon-btn" id="close-brief" aria-label="Close">'+icon("close")+'</button></div><h2 id="brief-title"></h2><p id="brief-body"></p><div class="preview-note" id="brief-note"></div><button class="btn btn-primary btn-block" id="done-brief" type="button">Back to studio</button></dialog>');
  const dialog=document.querySelector("#brief-dialog");
  document.querySelector("#brief").addEventListener("click",()=>{const b=creativeBrief(profile.style,profile.district);document.querySelector("#brief-title").textContent=b.title;document.querySelector("#brief-body").textContent=b.body;document.querySelector("#brief-note").textContent=b.note;dialog.showModal();});
  for(const id of ["#close-brief","#done-brief"])document.querySelector(id).addEventListener("click",()=>dialog.close());
}
function renderProfile(){
  studioShell("profile",'<section class="profile-page"><h2>Your creator identity.</h2><p>Make your studio feel like you. Changes are saved only in this browser session.</p><section class="surface"><div class="identity"><div class="avatar">'+esc(initials(profile.name))+'</div><div><h3>'+esc(profile.name)+'</h3><p>MPGhoomo creator preview</p></div></div><form id="profile-form"><div class="field"><label for="profile-name">Creator name</label><input id="profile-name" name="name" required maxlength="70" value="'+esc(profile.name)+'"></div><div class="field"><label for="profile-email">Email address (demo)</label><input id="profile-email" name="email" type="email" required maxlength="120" value="'+esc(profile.email)+'"></div><div class="form-row"><div class="field"><label for="profile-district">Home district</label><select id="profile-district" name="district" required>'+districtOptions(profile.district)+'</select></div><div class="field"><label for="profile-style">Creative direction</label><select id="profile-style" name="style" required>'+styleOptions(profile.style)+'</select></div></div><div class="field"><label for="profile-social">Public social link (optional)</label><input id="profile-social" type="url" name="social" maxlength="240" value="'+esc(profile.social)+'" placeholder="https://…"></div><div class="form-error" role="alert" id="profile-error"></div><button class="btn btn-primary" type="submit">Save profile '+icon("check")+'</button></form></section></section>');
  document.querySelector("#profile-form").addEventListener("submit",e=>{e.preventDefault();try{save(Object.fromEntries(new FormData(e.target)));renderProfile();toast("Your demo profile has been updated.");}catch(err){document.querySelector("#profile-error").textContent=err.message;}});
}
function toast(message){const old=document.querySelector(".toast");old?.remove();const t=document.createElement("div");t.className="toast";t.setAttribute("role","status");t.textContent=message;document.body.append(t);setTimeout(()=>t.remove(),3500);}
function renderCreatorWorkspace(route){const w=creatorWorkspace(),body=route==="portfolio"?renderPortfolio(profile,w):route==="content"?renderContent(profile,w):renderCreatorCollabs(profile,w);studioShell(route,body);initCreatorStudio(app.querySelector(".c6-root"),route,profile,w,()=>renderCreatorWorkspace(route));}
let renderEpoch=0;
async function render(){const ticket=++renderEpoch;
  if(LIVE_MODE){const live=liveRoute(location.hash);if(live){const next=new URL("./live/",location.href);const via=new URLSearchParams(location.search).get("via");if(via)next.searchParams.set("via",via);const place=new URLSearchParams(location.hash.split("?")[1]||"").get("place");if(place)next.searchParams.set("place",place);next.hash=live;location.replace(next.href);return;}}
  if(LIVE_MODE&&!liveCatalog){
   try{await loadCatalog();}catch(e){if(ticket===renderEpoch){console.warn("Live catalog unavailable",e);app.removeAttribute("aria-busy");}return;}
   if(ticket!==renderEpoch)return;
  }
  cleanupPublic();
  if(isPublicRoute(location.hash)){renderPublic(app,location.hash);refreshLanguage(app);app.removeAttribute("aria-busy");return;}
  const route=normalizeRoute(location.hash,signedIn);
  const wanted="#"+route;
  if(location.hash!==wanted)history.replaceState(null,"",wanted);
  document.title=(route==="dashboard"?"Studio overview":route==="profile"?"Creator profile":route==="portfolio"?"Public portfolio":route==="content"?"Content studio":route==="collaborations"?"Creator connect":route==="login"?"Sign in":"Join the creators")+" · MPGhoomo";
  if(route==="dashboard")renderDashboard();else if(route==="profile")renderProfile();else if(["portfolio","content","collaborations"].includes(route))renderCreatorWorkspace(route);else if(route==="login")renderLogin();else renderRegister();
  refreshLanguage(app);app.removeAttribute("aria-busy");
}
installLanguage(app);
window.addEventListener("hashchange",()=>{if(location.hash!=="#register")step=0;render();window.scrollTo(0,0);});
render();
window.addEventListener("pageshow",e=>{if(LIVE_MODE&&e.persisted)loadCatalog({force:true}).then(render).catch(()=>{});});

if(LIVE_MODE&&"serviceWorker" in navigator&&location.protocol==="https:")navigator.serviceWorker.register("./sw.js").catch(()=>{});
