import {chromium} from "playwright";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
const base=process.env.BROWSER_BASE_URL||"http://127.0.0.1:8765";
const browser=await chromium.launch({headless:true});
try{
 const context=await browser.newContext({viewport:{width:1365,height:900},geolocation:{latitude:22.7196,longitude:75.8577},permissions:["geolocation"]});
 const page=await context.newPage();
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 for(const path of ["/app.mjs","/discovery.mjs","/admin/entry.mjs","/live/client.mjs"]){const r=await page.request.get(base+path);assert.equal(r.status(),200,path);assert.match(r.headers()["content-type"],/^(application|text)\/javascript\b/,path);assert.equal(r.headers()["x-content-type-options"],"nosniff",path);}
 const empty=await browser.newPage();await empty.route("**/api/v1/catalog",async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,records:[]}});});await empty.goto(base+"/");await empty.locator(".mp-empty-hero").waitFor();assert.equal(await empty.locator(".mp-tile").count(),0);assert.equal(await empty.locator(".mp-reading-room").count(),1);await empty.close();
 let catalogs=0;let auths=0;
 page.on("request",r=>{if(r.url().endsWith("/api/v1/catalog"))catalogs++;if(r.url().endsWith("/api/v1/auth/me"))auths++;});
 await page.route("**/api/v1/catalog",async route=>{await new Promise(r=>setTimeout(r,500));await route.continue();});
 await page.goto(base+"/",{waitUntil:"domcontentloaded"});
 assert.equal(await page.locator("#app .g9-guide").count(),0,"SEO fallback must not render with JS enabled");
 await page.locator(".mp-hero").waitFor();
 await page.locator(".d-nearbar strong").filter({hasText:"Your location"}).waitFor();
 assert.ok(await page.locator("#d-near-results .d-card").count()>0,"Automatic GPS recommendations");
 assert.equal(await page.locator("#mp-map,.mp-map-grid").count(),0,"Coordinate map removed");
 assert.equal(await page.locator(".mp-reading-card").count(),4);
 assert.equal(await page.locator("#d-search-results .d-card").count(),1,"Default explorer must show published destination cards");
 assert.equal(await page.locator("#d-explore-query").isVisible(),true);
 await page.locator("#d-explore-query").fill("not-a-published-place");
 assert.equal(await page.locator("#d-search-results .d-card").count(),0);
 assert.match(await page.locator("#d-search-results").innerText(),/No matching places/);
 assert.equal(await page.locator("#d-query").inputValue(),"not-a-published-place");
 await page.locator("#explore [data-clear]").first().click();
 assert.equal(await page.locator("#d-search-results .d-card").count(),1);
 assert.equal(await page.locator("#d-explore-query").inputValue(),"");
 assert.equal(await page.locator(".mp-reels .d-reel").count(),6);
 for(const [width,slots] of [[1365,6],[1100,5],[850,4],[650,3],[390,2]]){
  await page.setViewportSize({width,height:900});
  const shelf=await page.locator(".mp-reels .d-reels").evaluate(track=>{const card=track.querySelector(".d-reel"),gap=parseFloat(getComputedStyle(track).columnGap);return {width:track.clientWidth,card:card.getBoundingClientRect().width,gap,height:card.getBoundingClientRect().height};});
  assert.ok(Math.abs((shelf.width+shelf.gap)/(shelf.card+shelf.gap)-slots)<.08,"Compact reel shelf at "+width+": "+JSON.stringify(shelf));
  assert.ok(shelf.height<340,"Compact reel card height at "+width);
 }
 for(const width of [1365,768,390]){
  await page.setViewportSize({width,height:900});
  const checks=await page.evaluate(()=>{
   const pass=document.querySelector(".g9-growth-entry"),reading=document.querySelector(".mp-reading-room");
   return {pass:parseFloat(getComputedStyle(pass).paddingLeft),read:parseFloat(getComputedStyle(reading).paddingLeft),width:document.documentElement.scrollWidth,view:document.documentElement.clientWidth};
  });
  assert.ok(checks.pass>=20&&checks.read>=17,"Banner padding at "+width);
  assert.ok(checks.width<=checks.view+2,"Page horizontal overflow: "+JSON.stringify(checks));
 }
 await page.setViewportSize({width:1365,height:900});
 const navigation=await browser.newPage();
 for(const path of ["/live","/live/#login","/live/#submit-entry"]){
  await navigation.goto(base+path);await navigation.locator(".l-header .l-brand").waitFor();
  assert.equal(new URL(await navigation.locator(".l-brand").getAttribute("href"),navigation.url()).pathname,"/");
  assert.equal(await navigation.locator(".l-home-link").isVisible(),true);
  await navigation.locator(".l-brand").click();
  await navigation.locator(".mp-hero").waitFor();
  assert.equal(new URL(navigation.url()).pathname,"/");
 }
 await navigation.close();
 await page.locator("#d-city").selectOption("Bhopal");assert.match(await page.locator(".d-nearbar strong").innerText(),/Bhopal/);
 assert.match(await page.locator(".d-hero-label").innerText(),/Test heritage village/);assert.equal(await page.locator(".mp-tile").filter({hasText:"Kalakund"}).count(),0);
 const requestsBefore={catalogs,auths};
 await page.evaluate(()=>{location.hash="#place/browser-place";});
 await page.locator(".v4-root").waitFor();
 assert.deepEqual({catalogs,auths},requestsBefore,"Internal navigation must not refetch the catalog or session");assert.match(await page.locator("#v4-attractions").innerText(),/Test attraction/);
 await page.evaluate(()=>{location.hash="#home";});
 await page.locator(".mp-hero").waitFor();
 assert.match(await page.locator(".d-nearbar strong").innerText(),/Bhopal/);
 await page.evaluate(()=>{location.hash="#place/browser-place";});
 await page.locator(".v4-root").waitFor();
 assert.deepEqual({catalogs,auths},requestsBefore);
 await page.locator("[data-v4-visited]").click();await page.locator("[data-v4-visited][aria-pressed=true]").waitFor();
 await page.goto(base+"/admin/");await page.locator("#l-auth").waitFor();await page.locator('input[name="email"]').fill("admin@example.test");await page.locator('input[name="password"]').fill("Browser-test-password-123");await page.locator('#l-auth button[type="submit"]').click();
 await page.locator(".admin-shell").waitFor();await page.locator('a[href="#destinations/new"]').first().click();await page.locator("#record").waitFor();
 for(const [name,value] of Object.entries({title:"New published village",hindi:"नया गाँव",district:"Dhar",latitude:"22.4",longitude:"75.8",description:"New published browser record",source:"https://example.org/"}))await page.locator('#record [name="'+name+'"]').fill(value);
 await page.locator('#record select[name="category"]').selectOption("Nature");await page.locator('#record input[name="featured"]').check();await page.locator('#record button[type="submit"]').click();
 await page.locator('#decision select[name="action"] option[value="submit"]').waitFor({state:"attached"});
 for(const [act,next] of [["submit","approve"],["approve","publish"],["publish","publish"]]){await page.locator('#decision select[name="action"]').selectOption(act);await page.locator('#decision button[type="submit"]').click();await page.locator('#decision select[name="action"] option[value="'+next+'"]').waitFor({state:"attached"});await page.locator("#notice").filter({hasText:"Review decision saved"}).waitFor();}
 const response=await page.request.get(base+"/destinations/");assert.equal(response.status(),200);assert.match(await response.text(),/New published village/);
 await page.goto(base+"/");await page.locator(".mp-hero").waitFor();assert.match(await page.locator(".mp-bento").innerText(),/New published village/);
 await page.locator('footer a[href="./privacy.html"]').click();await page.locator("h1").filter({hasText:"Privacy Policy"}).waitFor();assert.match(await page.locator("main").innerText(),/Google advertising/);
 await page.goto(base+"/contact.html");await page.locator("#support-form").waitFor();await page.locator('#support-form input[name="email"]').fill("browser-visitor@example.test");await page.locator('#support-form select[name="topic"]').selectOption("General feedback");await page.locator('#support-form textarea[name="message"]').fill("Browser smoke support message.");await page.locator('#support-form input[name="consent"]').check();await page.locator('#support-form button[type="submit"]').click();await page.locator("#trust-status").filter({hasText:"Message received"}).waitFor();
 await page.goto(base+"/cookies.html");await page.locator("[data-disable-ads]").click();assert.equal(await page.evaluate(()=>localStorage.getItem("mpghoomo.google.ads")),"no");
 await page.goto(base+"/admin/#support");await page.locator("td").filter({hasText:"Browser smoke support message."}).waitFor();
 assert.deepEqual(errors,[]);
 // Permission denial is an ordinary fallback, not a blocker for browsing.
 const blocked=await browser.newPage();
 await blocked.addInitScript(()=>{Object.defineProperty(navigator,"geolocation",{value:{getCurrentPosition(_ok,error){error({code:1});}}});Object.defineProperty(navigator,"permissions",{value:{query:async()=>({state:"denied"})}});});
 await blocked.goto(base+"/");await blocked.locator(".mp-hero").waitFor();
 await blocked.locator("#d-location-status").filter({hasText:"Location access is blocked"}).waitFor();
 await blocked.locator("#d-city").selectOption("Indore");assert.ok(await blocked.locator("#d-near-results .d-card").count()>0);
 await blocked.close();
 const local=await browser.newContext({viewport:{width:390,height:844},geolocation:{latitude:22.15156,longitude:77.06253,accuracy:40},permissions:["geolocation"]});
 const sirali=await local.newPage();
 const raw=JSON.parse(readFileSync(new URL("../backend/district_catalog.json",import.meta.url),"utf8"));
 const districtRecords=Object.entries(raw.records).flatMap(([kind,rows])=>rows.map(({id,...data})=>({id,kind,data,inquiry_enabled:false})));
 await sirali.route("**/api/v1/catalog",async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,records:[...data.records,...districtRecords]}});});
 await sirali.goto(base+"/");
 await sirali.locator(".d-nearbar strong").filter({hasText:"near Sirali"}).waitFor();
 const nearText=await sirali.locator("#d-near-results").innerText();
 assert.match(nearText,/Makdai/);assert.match(nearText,/Charuwa/);assert.match(nearText,/Handia/);
 assert.ok(!nearText.includes("Test heritage village"),"Distant catalog destinations do not leak into nearby");
 assert.equal(await sirali.locator("#d-district").count(),0);
 assert.equal(await sirali.locator("#d-search-results .d-card").count(),8);
 await sirali.locator("#d-show-all").click();
 assert.ok(await sirali.locator("#d-search-results .d-card").count()>8);
 await sirali.locator("#explore [data-clear]").first().click();
 assert.equal(await sirali.locator("#d-search-results .d-card").count(),8);
 await sirali.locator("#d-query").fill("Harda");
 assert.match(await sirali.locator("#d-search-results").innerText(),/Makdai/);
 await sirali.locator("#d-city").selectOption("Harda");
 assert.match(await sirali.locator(".d-nearbar strong").innerText(),/Harda/);
 await local.close();

 // Real contribution flow via the public homepage, auth return, GPS, photo upload and admin review.
 const contributor=await browser.newContext({viewport:{width:390,height:844},geolocation:{latitude:22.15156,longitude:77.06253,accuracy:25},permissions:["geolocation"]});
 const cp=await contributor.newPage();
 await cp.goto(base+"/");await cp.locator(".mp-entry-cta").waitFor();
 await cp.locator(".mp-entry-button").click();await cp.locator("#l-place-entry").waitFor();
 assert.equal(await cp.locator('[name="create_account"]').isChecked(),true);
 await cp.locator('[name="create_account"]').uncheck();
 assert.equal(await cp.locator('[name="account_password"]').isVisible(),false);
 await cp.locator('[name="create_account"]').check();
 await cp.locator('[name="contact_name"]').fill("Browser contributor");
 await cp.locator('[name="contact_email"]').fill("entry-browser@example.test");
 await cp.locator('[name="account_password"]').fill("Browser-entry-password-123");
 await cp.locator('[name="account_policy"]').check();
 const form=cp.locator("#l-place-entry");
 for(const [k,v] of Object.entries({title:"Browser community discovery",hindi:"स्थानीय स्थल",city:"Sirali",location:"Public access near village",description:"A scenic local public viewpoint discovered during a personal visit.",visited_on:"2025-01-01",contact_phone:"9876543210",public_credit:"Browser explorer",source:"https://example.org/community-place"}))await form.locator('[name="'+k+'"]').fill(v);
 await form.locator('[name="district"]').selectOption("Harda");await form.locator('[name="category"]').selectOption("Nature");
 await form.locator("[data-entry-gps]").click();await form.locator("[data-entry-location]").filter({hasText:"GPS accuracy"}).waitFor();
 assert.equal(await form.locator('[name="latitude"]').inputValue(),"22.151560");
 const photo=await cp.evaluate(()=>{const canvas=document.createElement("canvas");canvas.width=420;canvas.height=300;const ctx=canvas.getContext("2d");ctx.fillStyle="#335533";ctx.fillRect(0,0,420,300);return canvas.toDataURL("image/jpeg").split(",")[1];});
 await form.locator('[name="photos"]').setInputFiles({name:"test-place.jpg",mimeType:"image/jpeg",buffer:Buffer.from(photo,"base64")});await form.locator(".entry-thumbs img").waitFor();
 for(const k of ["firsthand","rights","privacy"])await form.locator('[name="'+k+'"]').check();
 await form.locator('button[type="submit"]').click();
 const submitted=cp.locator(".entry-status-card").filter({hasText:"Browser community discovery"});await submitted.waitFor();assert.match(await submitted.innerText(),/Pending verification/);
 const sid=(await submitted.locator("small").innerText()).split("Reference: ")[1];
 await page.goto(base+"/admin/#suggestions");await page.locator('a[href="#suggestions/'+sid+'"]').click();await page.locator("#entry-review").waitFor();
 assert.match(await page.locator(".entry-private").innerText(),/entry-browser@example.test/);await page.locator(".entry-review-photos img").waitFor();
 await page.locator('#entry-review [name="verified"]').check();await page.locator('#entry-review [name="note"]').fill("Browser verification passed.");
 page.once("dialog",d=>d.accept());await page.locator('#entry-review button[value="published"]').click();
 await page.locator("#notice").filter({hasText:"Destination and photographs published"}).waitFor();
 await cp.reload();await cp.locator(".entry-status-card").filter({hasText:"Browser community discovery"}).locator("a").waitFor();
 const actual=await cp.request.get(base+"/api/v1/public/destinations/entry-"+sid);assert.equal(actual.status(),200);const publicData=(await actual.json()).data;assert.equal(publicData.city,"Sirali");assert.equal(publicData.credit,"Browser explorer");assert.ok(!JSON.stringify(publicData).includes("entry-browser@example.test"));
 await cp.goto(base+"/#place/entry-"+sid);await cp.locator(".v4-root").waitFor();assert.match(await cp.locator(".v4-root").innerText(),/Browser community discovery/);
 await contributor.close();
 console.log("Production browser smoke passed: public homepage, detail, guest visit, admin authentication, draft creation, review/publish, dynamic SEO and refreshed homepage.");
}finally{await browser.close();}
