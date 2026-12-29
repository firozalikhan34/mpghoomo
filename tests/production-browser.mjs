import {chromium} from "playwright";
import assert from "node:assert/strict";
import {readFileSync,mkdirSync} from "node:fs";
const base=process.env.BROWSER_BASE_URL||"http://127.0.0.1:8765";
const browser=await chromium.launch({headless:true});
const screenshots=process.env.BUSINESS_SCREENSHOT_DIR||"";
if(screenshots)mkdirSync(screenshots,{recursive:true});
async function profileCheck(p,category,item,slug){
 const profile=p.locator(".pb-profile");await profile.locator(".pb-type").filter({hasText:category}).waitFor();await profile.locator(".pb-item").filter({hasText:item}).waitFor();
 assert.equal(await profile.locator(".pb-type").innerText(),category);
 assert.equal(await profile.locator(".pb-item").filter({hasText:item}).count(),1);
 assert.equal(await profile.locator('a[href^="tel:+91"]').count(),1);
 assert.equal(await profile.locator('a[href^="https://wa.me/"]').count(),1);
 assert.equal(await profile.locator('a[href^="#book/"]').count(),0);
 for(const width of [1365,390]){
  await p.setViewportSize({width,height:900});
  const layout=await profile.evaluate(e=>{const g=e.querySelector(".pb-gallery"),c=e.querySelector(".pb-contact");return {scroll:document.documentElement.scrollWidth,viewport:innerWidth,gallery:g.getBoundingClientRect().height,galleryX:g.getBoundingClientRect().x,galleryY:g.getBoundingClientRect().y,galleryW:g.getBoundingClientRect().width,contactX:c.getBoundingClientRect().x,contactY:c.getBoundingClientRect().y};});
  assert.ok(layout.scroll<=layout.viewport+1,category+" overflow at "+width+": "+JSON.stringify(layout));
  assert.ok(layout.gallery>=180&&layout.gallery<=400,category+" gallery size at "+width);
  if(width>700)assert.ok(layout.contactX>=layout.galleryX+layout.galleryW-1,category+" desktop contact alignment");
  else assert.ok(layout.contactY>=layout.galleryY+layout.gallery-1,category+" mobile contact alignment");
  if(screenshots)await p.screenshot({path:screenshots+"/"+slug+"-"+width+".png",fullPage:true,animations:"disabled"});
 }
}
try{
 const context=await browser.newContext({viewport:{width:1365,height:900},geolocation:{latitude:22.7196,longitude:75.8577},permissions:["geolocation"]});
 const page=await context.newPage();
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 for(const path of ["/app.mjs","/discovery.mjs","/admin/entry.mjs","/live/client.mjs"]){const r=await page.request.get(base+path);assert.equal(r.status(),200,path);assert.match(r.headers()["content-type"],/^(application|text)\/javascript\b/,path);assert.equal(r.headers()["x-content-type-options"],"nosniff",path);}
 const empty=await browser.newPage();await empty.route("**/api/v1/catalog",async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,records:[]}});});await empty.goto(base+"/");await empty.locator(".mp-empty-hero").waitFor();assert.equal(await empty.locator(".mp-tile").count(),0);assert.equal(await empty.locator(".mp-reading-room").count(),1);await empty.close();
 // Isolated published-catalog fixture: test the real homepage across the annual season boundaries.
 const seasonal=await browser.newPage({viewport:{width:1365,height:900}});
 const seasonalErrors=[];seasonal.on("pageerror",e=>seasonalErrors.push(e.message));
 const seasonalPlaces=[["pachmarhi","Pachmarhi","Narmadapuram","Nature"],["khajuraho","Khajuraho","Chhatarpur","Heritage"],["maheshwar","Maheshwar","Khargone","Heritage"],["mandu","Mandu","Dhar","Heritage"],["orchha","Orchha","Niwari","Heritage"],["tamia","Tamia","Chhindwara","Nature"],["amarkantak","Amarkantak","Anuppur","Spiritual"],["patalpani","Patalpani","Indore","Nature"]];
 await seasonal.route("**/api/v1/catalog",async route=>{
  const response=await route.fetch(),data=await response.json(),sample=data.records.find(r=>r.kind==="destinations");
  assert.ok(sample,"Published destination test fixture required");
  const records=seasonalPlaces.map(([id,title,district,category],i)=>({...sample,id,data:{...sample.data,title,hindi:title,title_hi:title,district,category,latitude:22.5+i*.1,longitude:76+i*.1}}));
  await route.fulfill({response,json:{...data,records}});
 });
 for(const [day,key,label] of [["2026-12-22","winter","Winter Special"],["2027-05-15","summer","Summer Special"],["2027-08-15","monsoon","Monsoon Special"]]){
  await seasonal.clock.setFixedTime(new Date(day+"T12:00:00+05:30"));await seasonal.setViewportSize({width:1365,height:900});await seasonal.goto(base+"/");
  const shelf=seasonal.locator("#explore + #season-special");await shelf.waitFor();
  assert.equal(await shelf.getAttribute("data-season"),key);assert.equal(await shelf.locator("h2").innerText(),label);
  const ids=await shelf.locator("[data-season-place]").evaluateAll(els=>els.map(e=>e.dataset.seasonPlace));
  assert.equal(new Set(ids).size,ids.length);assert.ok(ids.length>0&&ids.length<=4);
  if(key==="summer")assert.ok(ids.every(id=>["pachmarhi","tamia","amarkantak"].includes(id)));
  if(key==="monsoon")assert.ok(ids.every(id=>["pachmarhi","tamia","amarkantak","patalpani","mandu","maheshwar"].includes(id)));
  for(const width of [1365,390]){
   await seasonal.setViewportSize({width,height:900});
   const grid=await shelf.locator(".mp-season-grid").evaluate(e=>({columns:getComputedStyle(e).gridTemplateColumns.trim().split(/\s+/).length,width:e.getBoundingClientRect().width,viewport:innerWidth}));
   assert.equal(grid.columns,width===1365?4:2);assert.ok(grid.width<=grid.viewport);
   const match=await shelf.evaluate(e=>{
    const style=(selector,root=document)=>getComputedStyle(root.querySelector(selector));
    const card=style(".d-card",e),other=style("#explore .d-card"),title=style("h2",e),nearTitle=style("#nearby .mp-heading h2");
    return {sectionBg:getComputedStyle(e).backgroundColor,sectionImage:getComputedStyle(e).backgroundImage,
     cardBg:card.backgroundColor,otherBg:other.backgroundColor,cardRadius:card.borderRadius,otherRadius:other.borderRadius,
     font:title.fontFamily,nearFont:nearTitle.fontFamily,titleColor:title.color,nearColor:nearTitle.color,
     photo:style(".d-photo",e).height,otherPhoto:style("#explore .d-card .d-photo").height,
     x:e.getBoundingClientRect().x,exploreX:document.querySelector("#explore").getBoundingClientRect().x};
   });
   assert.equal(match.sectionBg,"rgba(0, 0, 0, 0)");assert.equal(match.sectionImage,"none");
   assert.equal(match.cardBg,match.otherBg);assert.equal(match.cardRadius,match.otherRadius);
   assert.equal(match.font,match.nearFont);assert.equal(match.titleColor,match.nearColor);
   assert.equal(match.photo,match.otherPhoto);assert.ok(Math.abs(match.x-match.exploreX)<1);
   if(screenshots)await shelf.screenshot({path:screenshots+"/season-"+key+"-"+width+".png",animations:"disabled"});
  }
  if(key==="winter"){
   await shelf.locator("[data-season-more]").click();
   const next=await shelf.locator("[data-season-place]").evaluateAll(els=>els.map(e=>e.dataset.seasonPlace));
   assert.notDeepEqual(next,ids);assert.equal(next.length,4);
   const save=shelf.locator("[data-save]").first();await save.click();assert.equal(await save.getAttribute("aria-pressed"),"true");
  }
 }
 // Hero recommendations must never overlay the live slide caption or controls.
 await seasonal.emulateMedia({reducedMotion:"reduce"});
 for(const width of [1920,1365,1024,768,390,320]){
  await seasonal.setViewportSize({width,height:900});
  await seasonal.locator(".mp-hero-frame").waitFor();
  await seasonal.locator('[data-hero="1"]').click();
  await seasonal.locator(".d-hero-label h3").evaluate(e=>{e.textContent="Sanjay–Dubri Forest Landscape and Ancient Temple Heritage Trail";});
  const layout=await seasonal.locator(".mp-stage").evaluate(stage=>{
   const rect=s=>{const el=stage.querySelector(s),r=el.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height,scroll:el.scrollWidth,client:el.clientWidth};};
   return {frame:rect(".mp-hero-frame"),label:rect(".d-hero-label"),title:rect(".d-hero-label h3"),card:rect(".mp-postcard"),controls:rect(".mp-slidebar"),arrow:rect("#mp-hero-link"),stage:stage.getBoundingClientRect().toJSON(),viewport:innerWidth};
  });
  const {frame,label,title,card,controls,arrow,stage,viewport}=layout;
  assert.ok(card.top>=frame.bottom-1,"Postcard overlaps hero at "+width+": "+JSON.stringify(layout));
  assert.ok(controls.top>=frame.bottom-1,"Controls overlap hero at "+width);
  assert.ok(label.left>=frame.left-1&&label.right<=arrow.left+1&&label.top>=frame.top-1&&label.bottom<=frame.bottom+1,"Caption clipped at "+width+": "+JSON.stringify(layout));
  assert.ok(title.scroll<=title.client+1,"Destination title overflows at "+width);
  assert.ok(card.left>=stage.left-1&&card.right<=stage.right+1&&frame.right<=viewport+1,"Hero overflows viewport at "+width);
  if(screenshots)await seasonal.locator(".mp-hero").screenshot({path:screenshots+"/hero-layout-"+width+".png",animations:"disabled"});
 }
 assert.deepEqual(seasonalErrors,[]);await seasonal.close();
 // Server-rendered event pages remain accessible without the explorer or JavaScript.
 const eventVisitor=await browser.newContext({javaScriptEnabled:false});
 const eventPage=await eventVisitor.newPage();
 await eventPage.goto(base+"/guides/events/");
 await eventPage.getByRole("heading",{name:"Events & Festivals in Madhya Pradesh"}).waitFor();
 await eventPage.locator('a[href="/guides/events/mandu-festival-2026/"]').first().click();
 await eventPage.getByRole("heading",{name:"Mandu Festival 2026",exact:true}).waitFor();
 await eventPage.getByRole("heading",{name:"Day-wise programme & schedule"}).waitFor();
 assert.match(await eventPage.locator("main").innerText(),/Abhijeet Sawant/);
 assert.equal(await eventPage.locator('link[rel="canonical"]').getAttribute("href"),base+"/guides/events/mandu-festival-2026/");
 await eventVisitor.close();
 // Verify pageview collection before the remaining browser smoke assertions.
 const traffic=await browser.newContext({userAgent:"Mozilla/5.0 Chrome/140.0 Safari/537.36"});
 const visit=await traffic.newPage();
 const counted=()=>visit.waitForResponse(r=>r.url().endsWith("/api/v1/pageviews")&&r.request().method()==="POST");
 let observed=counted();
 await visit.goto(base+"/");
 assert.equal((await (await observed).json()).counted,true);
 await visit.locator(".mp-hero").waitFor();
 observed=counted();
 await visit.evaluate(()=>{location.hash="#place/browser-place";});
 assert.equal((await (await observed).json()).counted,true);
 await visit.locator(".v4-root").waitFor();
 observed=counted();
 await visit.goto(base+"/destinations/browser-place/");
 assert.equal((await (await observed).json()).counted,true);
 await traffic.close();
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
  const shelf=await page.locator(".mp-reels .d-reels").evaluate(track=>{
   const card=track.querySelector(".d-reel"),gap=parseFloat(getComputedStyle(track).columnGap),image=card.querySelector("img"),copy=card.querySelector(".d-reel-copy");
   const bounds=card.getBoundingClientRect(),picture=image.getBoundingClientRect(),overlay=copy.getBoundingClientRect();
   return {width:track.clientWidth,card:bounds.width,gap,height:bounds.height,imageWidth:picture.width,imageHeight:picture.height,fit:getComputedStyle(image).objectFit,overlay:getComputedStyle(copy).position,overlayBackground:getComputedStyle(copy).backgroundColor,overlayBottom:bounds.bottom-overlay.bottom,overlayTop:overlay.top-bounds.top};
  });
  assert.ok(Math.abs((shelf.width+shelf.gap)/(shelf.card+shelf.gap)-slots)<.08,"Compact reel shelf at "+width+": "+JSON.stringify(shelf));
  assert.ok(shelf.height<340,"Compact reel card height at "+width);
  assert.ok(Math.abs(shelf.card-shelf.imageWidth)<=5&&Math.abs(shelf.height-shelf.imageHeight)<=5,"Full-height thumbnail at "+width);
  assert.equal(shelf.fit,"cover");
  assert.equal(shelf.overlay,"absolute");
  assert.equal(shelf.overlayBackground,"rgba(0, 0, 0, 0)");
  assert.ok(shelf.overlayBottom>=0&&shelf.overlayBottom<=3&&shelf.overlayTop>=0,"Text stays inside bottom overlay at "+width);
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
 // My Journey: a separate guest verifies the true empty state, then saves and visits
 // the existing fixture through the same public controls.
 const journeyContext=await browser.newContext({viewport:{width:1365,height:900}});
 const journeyPage=await journeyContext.newPage();
 await journeyPage.goto(base+"/#saved");
 await journeyPage.locator(".mpj-root").waitFor();
 for(const name of ["heart","pin","map"])assert.equal(await journeyPage.locator('[data-journey-count="'+name+'"]').innerText(),"0");
 assert.equal(await journeyPage.locator("[data-journey-empty]").count(),2);
 for(const width of [1365,768,390,320]){
  await journeyPage.setViewportSize({width,height:900});
  const layout=await journeyPage.locator(".mpj-root").evaluate(root=>{const sections=[...root.querySelectorAll(".mpj-collection")].map(e=>e.getBoundingClientRect().toJSON());return {sections,scroll:document.documentElement.scrollWidth,viewport:document.documentElement.clientWidth};});
  assert.ok(layout.scroll<=layout.viewport+2,"Journey horizontal overflow at "+width);
  if(width>620)assert.ok(Math.abs(layout.sections[0].top-layout.sections[1].top)<2,"Empty collections align on desktop");
  else assert.ok(layout.sections[1].top>=layout.sections[0].bottom-1,"Empty collections stack on mobile");
  if(screenshots)await journeyPage.locator(".mpj-root").screenshot({path:screenshots+"/my-journey-empty-"+width+".png",animations:"disabled"});
 }
 await journeyPage.goto(base+"/#place/browser-place");
 await journeyPage.locator(".v4-root").waitFor();
 await journeyPage.locator(".v4-root [data-save]").first().click();
 await journeyPage.locator(".v4-root [data-save][aria-pressed=true]").first().waitFor();
 await journeyPage.locator("[data-v4-visited]").click();
 await journeyPage.locator("[data-v4-visited][aria-pressed=true]").waitFor();
 await journeyPage.goto(base+"/#saved");
 await journeyPage.locator(".mpj-root").waitFor();
 for(const name of ["heart","pin","map"])assert.equal(await journeyPage.locator('[data-journey-count="'+name+'"]').innerText(),"1");
 assert.equal(await journeyPage.locator(".mpj-grid .d-card").count(),2);
 await journeyPage.locator('.mpj-collection:has(#mpj-saved-title) [data-save]').click();
 await journeyPage.locator('[data-journey-empty="saved"]').waitFor();
 assert.equal(await journeyPage.locator('[data-journey-count="heart"]').innerText(),"0");
 assert.equal(await journeyPage.locator('[data-journey-count="pin"]').innerText(),"1");
 await journeyPage.reload();
 await journeyPage.locator(".mpj-root").waitFor();
 assert.equal(await journeyPage.locator('[data-journey-count="pin"]').innerText(),"1");
 await journeyContext.close();

 await page.goto(base+"/admin/");await page.locator("#l-auth").waitFor();await page.locator('input[name="email"]').fill("admin@example.test");await page.locator('input[name="password"]').fill("Browser-test-password-123");await page.locator('#l-auth button[type="submit"]').click();
 await page.locator(".admin-shell").waitFor();
 await page.goto(base+"/admin/#events");
 const eventEditor=page.locator('form[data-event-id="mandu-festival-2026"]');
 await page.locator("details.event-existing").filter({hasText:"Mandu Festival 2026"}).locator("summary").click();
 await eventEditor.locator("[data-event-upload]").waitFor();
 const eventJpeg=await page.evaluate(()=>{const c=document.createElement("canvas");c.width=360;c.height=240;c.getContext("2d").fillRect(0,0,360,240);return c.toDataURL("image/jpeg").split(",")[1];});
 await eventEditor.locator("[data-event-upload]").setInputFiles({name:"festival-cover.jfif",mimeType:"image/jfif",buffer:Buffer.from(eventJpeg,"base64")});
 await eventEditor.locator("[data-event-upload-status]").filter({hasText:"Image uploaded"}).waitFor();
 const eventCover=await eventEditor.locator('[name="image_url"]').inputValue();
 assert.match(eventCover,/^\/api\/v1\/media\/[a-f0-9]{32}$/);
 await eventEditor.locator("[data-event-preview] img").waitFor({state:"visible"});
 await eventEditor.getByRole("button",{name:"Save event",exact:true}).click();
 await page.locator("[data-event-status]").filter({hasText:"saved successfully"}).waitFor();
 const coverVisitor=await browser.newContext();
 const coverPage=await coverVisitor.newPage();
 await coverPage.goto(base+"/guides/events/mandu-festival-2026/");
 const coverImg=coverPage.locator('.g9-event-cover img[src="'+eventCover+'"]');
 await coverImg.waitFor({state:"visible"});
 await coverPage.waitForFunction(url=>{const img=document.querySelector('.g9-event-cover img[src="'+url+'"]');return img&&img.complete&&img.naturalWidth>0;},eventCover);
 await coverPage.goto(base+"/guides/events/");
 await coverPage.locator('.g9-event-card img[src="'+eventCover+'"]').waitFor({state:"visible"});
 await coverVisitor.close();
 await page.goto(base+"/admin/#overview");
 await page.locator('a[href="#destinations/new"]').first().click();await page.locator("#record").waitFor();
 for(const [name,value] of Object.entries({title:"New published village",hindi:"नया गाँव",district:"Dhar",latitude:"22.4",longitude:"75.8",description:"New published browser record",source:"https://example.org/"}))await page.locator('#record [name="'+name+'"]').fill(value);
 await page.locator('#record select[name="category"]').selectOption("Nature");await page.locator('#record input[name="featured"]').check();await page.locator('#record button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Destination published successfully."}).waitFor();
 assert.equal(await page.locator('#decision select[name="action"]').count(),0);
 const newDestinationId=new URL(page.url()).hash.split("/").at(-1);
 await page.goto(base+"/admin/#destinations");
 await page.locator("#results th").filter({hasText:"Image status"}).waitFor();
 assert.equal(await page.locator("#results th").first().textContent(),"S.No.");
 const missingDestination=page.locator("#results tbody tr").filter({hasText:"New published village"});
 assert.match(await missingDestination.innerText(),/Missing image/);
 await missingDestination.getByRole("link",{name:"Open →"}).click();
 await page.locator("#record").waitFor();
 const cover64=await page.evaluate(()=>{const canvas=document.createElement("canvas");canvas.width=320;canvas.height=240;canvas.getContext("2d").fillRect(0,0,320,240);return canvas.toDataURL("image/jpeg").split(",")[1];});
 await page.locator("#upload").setInputFiles({name:"destination-cover.jfif",mimeType:"image/jfif",buffer:Buffer.from(cover64,"base64")});
 await page.locator("#upload-status").filter({hasText:"Image attached. Save & publish."}).waitFor();
 await page.locator('#record button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Destination published successfully."}).waitFor();
 const publicDestination=await (await page.request.get(base+"/api/v1/public/destinations/"+newDestinationId)).json();
 assert.match(publicDestination.data.image,/^\/api\/v1\/media\/[a-f0-9]{32}$/);
 await page.goto(base+"/admin/#destinations");
 const imageDestination=page.locator("#results tbody tr").filter({hasText:"New published village"});
 await imageDestination.getByText("Image added",{exact:true}).waitFor();
 await page.locator("#q").fill("New published village");
 await page.locator("#results tbody tr").first().waitFor();
 assert.equal(await page.locator("#results tbody tr").count(),1);
 assert.equal(await page.locator("#results tbody tr td").first().textContent(),"1");
 await page.goto(base+"/#place/"+newDestinationId);
 await page.locator(".v4-root").waitFor();
 await page.locator('img[src="'+publicDestination.data.image+'"]').first().waitFor({state:"visible"});
 const response=await page.request.get(base+"/destinations/");assert.equal(response.status(),200);assert.match(await response.text(),/New published village/);
 await page.goto(base+"/admin/#attractions/new");
 await page.locator("#record").waitFor();
 const attraction=page.locator("#record");
 await attraction.locator('[name="title"]').fill("Browser direct attraction");
 await attraction.locator('[name="destinationId"]').selectOption("browser-place");
 await attraction.locator('[name="category"]').fill("Spiritual");
 await attraction.locator('[name="description"]').fill("Direct admin publication without photo metadata.");
 await attraction.locator('[name="image"]').fill("https://example.org/attraction.jpg");
 assert.equal(await attraction.locator('[name="credit"]').getAttribute("required"),null);
 assert.equal(await attraction.locator('[name="license"]').getAttribute("required"),null);
 await attraction.getByRole("button",{name:"Save & publish",exact:true}).click();
 await page.locator("#notice").filter({hasText:"Attraction published successfully."}).waitFor();
 assert.equal(await page.locator('#decision select[name="action"]').count(),0);
 const publicAttractions=await (await page.request.get(base+"/api/v1/public/attractions?destination_id=browser-place")).json();
 const directAttraction=publicAttractions.find(x=>x.data.title==="Browser direct attraction");
 assert.ok(directAttraction);
 await page.locator('#record [name="title"]').fill("Browser updated attraction");
 await page.locator('#record button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Attraction published successfully."}).waitFor();
 assert.equal((await (await page.request.get(base+"/api/v1/public/attractions/"+directAttraction.id)).json()).data.title,"Browser updated attraction");
 await page.goto(base+"/admin/#attractions");
 await page.locator("#results th").filter({hasText:"Image status"}).waitFor();
 assert.equal(await page.locator("#results th").first().textContent(),"S.No.");
 await page.locator("#results tbody tr").filter({hasText:"Browser updated attraction"}).getByText("Image added",{exact:true}).waitFor();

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
 await sirali.emulateMedia({reducedMotion:"reduce"});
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
 const opening=await sirali.locator("#mp-hero-link").getAttribute("href");
 const initialPicks=await sirali.locator("#d-search-results .d-card-body").evaluateAll(nodes=>nodes.map(n=>n.getAttribute("href")));
 assert.equal(new Set(initialPicks).size,8);
 await sirali.evaluate(()=>{location.hash="#explore";});
 await sirali.locator("#d-explore-query").waitFor();
 assert.deepEqual(await sirali.locator("#d-search-results .d-card-body").evaluateAll(nodes=>nodes.map(n=>n.getAttribute("href"))),initialPicks,"Internal navigation keeps the visit's selection");
 await sirali.reload();await sirali.locator("#mp-hero-link").waitFor();
 assert.notEqual(await sirali.locator("#mp-hero-link").getAttribute("href"),opening,"Reload rotates the opening destination");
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
 assert.match(await form.locator("[data-entry-map]").getAttribute("href"),/google\.com\/maps\/search/);
 assert.ok(decodeURIComponent(await form.locator("[data-entry-map]").getAttribute("href")).includes("Browser community discovery"));
 assert.equal(await form.locator('[name="latitude"]').getAttribute("required"),null);
 assert.equal(await form.locator('[name="longitude"]').getAttribute("required"),null);
 assert.ok(await form.locator("[data-entry-pin]").isVisible());
 await form.locator("[data-entry-clear-pin]").click();
 assert.equal(await form.locator('[name="latitude"]').inputValue(),"");
 assert.equal(await form.locator('[name="longitude"]').inputValue(),"");
 assert.ok(!await form.locator("[data-entry-pin]").isVisible());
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
 const actual=await cp.request.get(base+"/api/v1/public/destinations/entry-"+sid);assert.equal(actual.status(),200);const publicData=(await actual.json()).data;assert.equal(publicData.city,"Sirali");assert.equal(publicData.credit,"Browser explorer");assert.equal(publicData.latitude,null);assert.equal(publicData.longitude,null);assert.ok(!JSON.stringify(publicData).includes("entry-browser@example.test"));
 await cp.goto(base+"/#place/entry-"+sid);await cp.locator(".v4-root").waitFor();assert.match(await cp.locator(".v4-root").innerText(),/Browser community discovery/);
 await contributor.close();

 // Local business owners can submit simple details and multiple photos in one action.
 const biz=await browser.newContext({viewport:{width:390,height:844}});
 const bp=await biz.newPage();await bp.goto(base+"/live/#register/business");
 const signup=bp.locator("#l-business-register");await signup.waitFor();
 for(const [k,v] of Object.entries({name:"Business tester",title:"Browser local hotel",location:"Main road",mobile:"9876543210",password:"Browser-business-password-123"}))await signup.locator('[name="'+k+'"]').fill(v);
 await signup.locator('[name="category"]').selectOption("Hotel");await signup.locator('[name="destinationId"]').selectOption("browser-place");
 assert.equal(await signup.locator('[name="email"]').getAttribute("required"),null);
 await signup.locator('[name="policy_version"]').check();await signup.locator('button[type="submit"]').click();
 await bp.locator(".l-business-card").filter({hasText:"Browser local hotel"}).waitFor();
 const mobileAccount=await (await bp.request.get(base+"/api/v1/auth/me")).json();
 assert.equal(mobileAccount.email,"");assert.equal(mobileAccount.mobile,"+919876543210");
 await bp.locator("[data-logout]").click();await bp.waitForURL("**/live/#browse");await bp.locator("#l-auth").waitFor({state:"detached"});await bp.goto(base+"/live/#login/business");
 await bp.locator('#l-auth [name="email"]').fill("+91 98765 43210");
 await bp.locator('#l-auth [name="password"]').fill("Browser-business-password-123");
 await bp.locator('#l-auth button[type="submit"]').click();
 await bp.locator(".l-business-card").filter({hasText:"Browser local hotel"}).waitFor();
 assert.equal((await (await bp.request.get(base+"/api/v1/auth/me")).json()).id,mobileAccount.id);
 await bp.locator(".l-business-card").filter({hasText:"Browser local hotel"}).locator('a[href^="#edit/"]').click();
 const details=bp.locator("#l-business-details");await details.waitFor();
 assert.equal(await bp.locator("#l-decision").count(),0);
 assert.equal(await details.locator('[name="source"],[name="credit"],[name="license"],[name="image"]').count(),0);
 await details.locator('[name="public_contact"]').fill("+91 98765 43210");
 assert.equal(await details.locator('[name="public_contact"]').inputValue(),"9876543210");
 await details.locator('[name="description"]').fill("Simple local hotel listing.");
 const b64s=await bp.evaluate(()=>["#447744","#997744"].map(color=>{const canvas=document.createElement("canvas");canvas.width=320;canvas.height=240;const c=canvas.getContext("2d");c.fillStyle=color;c.fillRect(0,0,320,240);return canvas.toDataURL("image/jpeg").split(",")[1];}));
 const webp64=await bp.evaluate(()=>{const canvas=document.createElement("canvas");canvas.width=320;canvas.height=240;canvas.getContext("2d").fillRect(0,0,320,240);const data=canvas.toDataURL("image/webp");if(!data.startsWith("data:image/webp;"))throw Error("Browser WebP encoder unavailable");return data.split(",")[1];});
 await details.locator("#l-business-photos").setInputFiles([{name:"room-0.jfif",mimeType:"application/octet-stream",buffer:Buffer.from(b64s[0],"base64")},{name:"room-1.webp",mimeType:"image/webp",buffer:Buffer.from(webp64,"base64")}]);
 await details.locator("[data-business-photo-status]").filter({hasText:"2 photos ready"}).waitFor();
 assert.equal(await details.locator(".l-business-thumbs img").count(),2);
 await details.locator('[name="photo_permission"]').check();
 await details.locator('button[type="submit"]').click();
 await bp.locator(".l-business-card .l-state").filter({hasText:"Pending approval"}).waitFor();
 const br=(await (await bp.request.get(base+"/api/v1/records")).json())[0];
 assert.equal(br.status,"review");assert.equal(br.data.mediaIds.length,2);assert.equal(br.data.public_contact,"+919876543210");
 await page.goto(base+"/admin/#businesses/"+br.id);
 await page.locator(".admin-business-photos img").first().waitFor();
 assert.equal(await page.locator(".admin-business-photos img").count(),2);
 assert.match(await page.locator(".editor-aside").innerText(),/Owner SMS OTP is not required/);
 page.once("dialog",d=>d.accept());
 await page.locator("[data-business-approve]").click();
 await page.locator("#notice").filter({hasText:"Business is now live."}).waitFor();
 await page.locator(".editor-aside").getByText("A public revision exists.",{exact:true}).waitFor();
 assert.equal(await page.locator('#decision select[name="action"] option[value="publish"]').count(),0);
 const publishedHotel=await bp.request.get(base+"/api/v1/public/businesses/"+br.id);
 assert.equal(publishedHotel.status(),200);
 assert.equal((await (await bp.request.get(base+"/api/v1/auth/me")).json()).phone_verified,false);
 await bp.locator("[data-business-refresh]").click();
 await bp.locator(".l-business-card .l-state").filter({hasText:/^Live$/}).waitFor();
 assert.equal(await bp.locator("#l-consent").count(),0);
 await bp.locator(".l-business-card").locator('a[href="#offers/'+br.id+'"]').click();
 const room=bp.locator("#l-offer");await room.waitFor();
 assert.equal(await room.locator('[name="credit"],[name="license"],[name="image"]').count(),0);
 for(const [k,v] of Object.entries({name:"Deluxe browser room",price:"1200",quantity:"3",capacity:"2",description:"Double room"}))await room.locator('[name="'+k+'"]').fill(v);
 await room.locator('[name="photo"]').selectOption(br.data.mediaIds[0]);
 await room.locator('button[type="submit"]').click();
 await bp.locator(".l-biz-catalogue .l-offer").filter({hasText:"Deluxe browser room"}).waitFor();
 assert.equal((await (await bp.request.get(base+"/api/v1/public/businesses/"+br.id)).json()).data.offers.length,0);
 await bp.locator('a[href="#workspace"]').first().click();
 await bp.locator(".l-business-card .l-state").filter({hasText:"Live · updates in review"}).waitFor();
 assert.equal(await bp.locator('a[href="#listing/businesses/'+br.id+'"]').count(),1);
 await page.reload();await page.locator("[data-business-approve]").waitFor();
 page.once("dialog",d=>d.accept());
 await page.locator("[data-business-approve]").click();
 await page.locator("#notice").filter({hasText:"Business is now live."}).waitFor();
 await page.locator(".editor-aside").getByText("A public revision exists.",{exact:true}).waitFor();
 const roomLive=(await (await bp.request.get(base+"/api/v1/public/businesses/"+br.id)).json());
 assert.equal(roomLive.data.offers[0].name,"Deluxe browser room");
 assert.equal(roomLive.booking_enabled,false);
 await bp.locator("[data-business-refresh]").click();
 await bp.locator(".l-business-card .l-state").filter({hasText:/^Live$/}).waitFor();
 await bp.locator('a[href="#listing/businesses/'+br.id+'"]').click();
 await bp.locator(".l-biz-catalogue .l-offer").filter({hasText:"Deluxe browser room"}).waitFor();
 assert.equal(await bp.locator('a[href^="#book/"]').count(),0);
 assert.equal(await bp.locator("#l-inquiry").count(),0,"Owners cannot enquire about their own business");
 assert.equal(await bp.locator(".pb-owner-bar").isVisible(),true);
 await bp.locator(".pb-all-photos").click();
 await bp.locator(".pb-lightbox[open]").waitFor();
 assert.equal(await bp.locator("[data-pb-count]").innerText(),"1 / 2");
 await bp.locator("[data-pb-next]").click();
 assert.equal(await bp.locator("[data-pb-count]").innerText(),"2 / 2");
 await bp.keyboard.press("Escape");
 assert.equal(await bp.locator(".pb-lightbox[open]").count(),0);
 await bp.goto(base+"/live/#business-account");
 await bp.getByRole("heading",{name:"Account settings",exact:true}).waitFor();
 assert.match(await bp.locator("main").innerText(),/Mobile: Not verified/);
 const visitor=await browser.newContext({viewport:{width:1365,height:900}});
 const vp=await visitor.newPage();const bizErrors=[];vp.on("pageerror",e=>bizErrors.push(e.message));bp.on("pageerror",e=>bizErrors.push(e.message));
 await vp.goto(base+"/live/#listing/businesses/"+br.id);
 await profileCheck(vp,"Hotel","Deluxe browser room","hotel");
 assert.equal(await vp.locator(".pb-owner-bar").count(),0);
 // Guest sign-in or signup must return to the exact public profile, not the generic dashboard.
 await vp.getByRole("link",{name:"Sign in to send an enquiry"}).click();
 await vp.locator("#l-auth").waitFor();
 await vp.getByRole("link",{name:"New here? Join free"}).click();
 await vp.locator('#l-auth [name="name"]').fill("Browser traveler");
 await vp.locator('#l-auth [name="email"]').fill("browser-business-traveler@example.test");
 await vp.locator('#l-auth [name="password"]').fill("Browser-traveler-password-123");
 await vp.locator('#l-auth [name="policy_version"]').check();
 await vp.locator('#l-auth button[type="submit"]').click();
 await vp.locator(".pb-profile").waitFor();
 assert.equal(new URL(vp.url()).hash,"#listing/businesses/"+br.id);
 await vp.locator("[data-pb-ask]").first().click();
 assert.match(await vp.locator("#l-inquiry textarea").inputValue(),/Deluxe browser room/);
 await vp.locator('#l-inquiry button[type="submit"]').click();
 await vp.locator("[data-pb-enquiry-status]").filter({hasText:"Enquiry sent"}).waitFor();
 await bp.goto(base+"/live/#inquiries");
 await bp.locator(".l-inbox .l-offer").filter({hasText:"Deluxe browser room"}).waitFor();
 // Exercise all seven category families in the actual owner UI and approved public UI.
 const cases=[
  ["Restaurant","Browser cafe","Poha plate","per plate","12",null,"food"],
  ["Handloom / saree shop","Browser handloom","Maheshwari saree","per piece","5",null,"shop"],
  ["Local guide","Browser guide","Heritage tour","per group",null,"8","guide"],
  ["Taxi / cab","Browser taxi","Local taxi","per trip","2","4","transport"],
  ["Adventure activity","Browser activities","Nature walk","per person",null,"10","activity"],
  ["Other","Browser services","Local service","per service",null,"2","other"]
 ];
 for(const [category,title,item,unit,quantity,capacity,slug] of cases){
  await bp.goto(base+"/live/#workspace");await bp.locator(".l-biz-home").waitFor();
  await bp.locator('.l-biz-top a[href="#edit/new/businesses"]').click();
  const form=bp.locator("#l-business-details");await form.waitFor();
  await form.locator('[name="title"]').fill(title);await form.locator('[name="category"]').selectOption(category);
  await form.locator('[name="destinationId"]').selectOption("browser-place");
  await form.locator('[name="location"]').fill("Market road");await form.locator('[name="public_contact"]').fill("9876543210");
  await form.locator('[name="description"]').fill("Test listing with category-specific details.");
  if(slug!=="other"){
   await form.locator("#l-business-photos").setInputFiles({name:slug+".jpg",mimeType:"image/jpeg",buffer:Buffer.from(b64s[0],"base64")});
   await form.locator("[data-business-photo-status]").filter({hasText:"1 photos ready"}).waitFor();
   await form.locator('[name="photo_permission"]').check();
  }
  await form.locator('button[type="submit"]').click();
  const card=bp.locator(".l-business-card").filter({hasText:title});await card.waitFor();
  assert.match(await card.locator(".l-state").innerText(),/Pending approval/);
  const rec=(await (await bp.request.get(base+"/api/v1/records")).json()).find(x=>x.data.title===title);
  await card.locator('a[href="#offers/'+rec.id+'"]').click();
  const offer=bp.locator("#l-offer");await offer.waitFor();
  await offer.locator('[name="name"]').fill(item);await offer.locator('[name="price"]').fill("650");
  await offer.locator('[name="unit"]').selectOption(unit);
  if(quantity!==null)await offer.locator('[name="quantity"]').fill(quantity);
  else assert.equal(await offer.locator('[name="quantity"]').getAttribute("type"),"hidden");
  if(capacity!==null)await offer.locator('[name="capacity"]').fill(capacity);
  else assert.equal(await offer.locator('[name="capacity"]').count(),0);
  if(slug!=="other"){
   const selected=rec.data.mediaIds[0];await offer.locator('[name="photo"]').selectOption(selected);
  }
  assert.equal(await offer.locator('[name="bookable"]').count(),slug==="transport"?1:0);
  await offer.locator('button[type="submit"]').click();
  await bp.locator(".l-biz-catalogue .l-offer").filter({hasText:item}).waitFor();
  assert.equal((await vp.request.get(base+"/api/v1/public/businesses/"+rec.id)).status(),404);
  await page.goto(base+"/admin/#businesses/"+rec.id);await page.locator("[data-business-approve]").waitFor();
  page.once("dialog",d=>d.accept());await page.locator("[data-business-approve]").click();
  await page.locator("#notice").filter({hasText:"Business is now live."}).waitFor();
  await bp.goto(base+"/live/#workspace");await bp.locator(".l-business-card").filter({hasText:title}).locator(".l-state").filter({hasText:/^Live$/}).waitFor();
  await vp.goto(base+"/live/#listing/businesses/"+rec.id);
  await profileCheck(vp,category,item,slug);
  assert.match(await vp.locator(".pb-item-bottom").innerText(),new RegExp(unit));
  if(slug==="other")assert.equal(await vp.locator(".pb-no-photo").isVisible(),true);
  assert.equal(await vp.locator(".pb-item-ask").count(),1);
  console.log("Business browser workflow passed:",category);
 }
 // Paid manual sponsorship from admin to owner to destination-only placements.
 await page.goto(base+"/admin/#sponsorships");await page.locator("#sponsor-settings").waitFor();
 await page.locator('#sponsor-settings [name="support_phone"]').fill("9876543210");
 await page.locator('#sponsor-settings button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Sponsorship settings saved."}).waitFor();
 await bp.goto(base+"/live/#workspace");
 await bp.locator('a[href="#promote/'+br.id+'"]').click();
 await bp.locator(".l-sponsor-home").waitFor();
 assert.equal(await bp.locator(".l-sponsor-package").count(),3);
 assert.equal(await bp.locator('.l-sponsor-help a[href="tel:+919876543210"]').count(),1);
 assert.equal(await bp.locator(".l-sponsor-campaign").count(),0);
 const manual=page.locator("#sponsor-manual");
 await manual.locator('[name="record_id"]').selectOption(br.id);
 await manual.locator('[name="package"]').selectOption("15d:9900");
 await manual.locator('[name="reference"]').fill("BROWSER-TEST-RECEIPT-001");
 await manual.locator('[name="received"]').check();
 page.once("dialog",d=>d.accept());await manual.locator('button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Paid sponsorship activated or scheduled."}).waitFor();
 await bp.locator("[data-sponsor-refresh]").click();
 await bp.locator(".l-sponsor-campaign .l-state").filter({hasText:/^Active$/}).waitFor();
 assert.match(await bp.locator(".l-sponsor-campaign").innerText(),/Manual payment recorded/);
 await vp.goto(base+"/#place/browser-place");
 await vp.locator("#v4-business-results .v4-biz[data-sponsor-ticket]").first().waitFor();
 assert.match(await vp.locator("#v4-business-results .v4-biz").first().innerText(),/Browser local hotel/);
 assert.equal(await vp.locator("#v4-business-results .mp-local-sponsored").count(),1);
 const cafe=(await (await bp.request.get(base+"/api/v1/records")).json()).find(x=>x.data.title==="Browser cafe");
 await manual.locator('[name="record_id"]').selectOption(cafe.id);
 await manual.locator('[name="package"]').selectOption("30d:17900");
 await manual.locator('[name="reference"]').fill("BROWSER-TEST-RECEIPT-002");
 await manual.locator('[name="received"]').check();
 page.once("dialog",d=>d.accept());await manual.locator('button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Paid sponsorship activated or scheduled."}).waitFor();
 await vp.reload();await vp.locator("#v4-business-results .v4-biz[data-sponsor-ticket]").first().waitFor();
 assert.equal(await vp.locator("#v4-business-results .mp-local-sponsored").count(),2);
 const sponsoredPositions=await vp.locator("#v4-business-results .v4-biz").evaluateAll(nodes=>nodes.flatMap((n,i)=>n.hasAttribute("data-sponsor-ticket")?[i+1]:[]));
 assert.deepEqual(sponsoredPositions,[1,4]);
 await vp.locator('[data-v4-filter="Food & tea"]').click();
 assert.equal(await vp.locator("#v4-business-results .mp-local-sponsored").count(),1);
 assert.match(await vp.locator("#v4-business-results .v4-biz").first().innerText(),/Browser cafe/);
 await vp.goto(base+"/live/#destination/browser-place");
 await vp.locator(".l-card[data-sponsor-ticket]").first().waitFor();
 assert.equal(await vp.locator(".l-card[data-sponsor-ticket]").count(),2);
 assert.deepEqual(await (await vp.request.get(base+"/api/v1/public-sponsorships/unrelated-place")).json(),[]);
 // Verify actual admin settings UI and public branding with an isolated test logo.
 await page.goto(base+"/admin/#settings");
 await page.locator("#site-logo-upload").waitFor();
 await page.locator('#settings [name="contact_phone"]').fill("9876543210");
 await page.locator('#settings [name="contact_whatsapp"]').fill("9876543211");
 await page.locator('#settings button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Site settings saved."}).waitFor();
 await page.locator('#site-logo-upload [name="logo_file"]').setInputFiles({name:"test-logo.jfif",mimeType:"image/jfif",buffer:Buffer.from(b64s[0],"base64")});
 await page.locator('#site-logo-upload button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Website logo published."}).waitFor();
 assert.equal(await page.locator(".sidebar .site-custom-logo").count(),1);
 await vp.goto(base+"/");await vp.locator(".d-header .site-custom-logo").waitFor();
 assert.equal(await vp.locator('.d-footer a[href="tel:+919876543210"]').count(),1);
 assert.equal(await vp.locator('.d-footer a[href="https://wa.me/919876543211"]').count(),1);
 await bp.goto(base+"/live/#workspace");await bp.locator(".l-header .site-custom-logo").waitFor();
 await vp.goto(base+"/contact.html");assert.equal(await vp.locator(".g9-custom-logo").count(),1);
 const payment=page.locator("#cashfree-settings");
 await payment.locator('[name="mode"]').selectOption("sandbox");
 await payment.locator('[name="app_id"]').fill("browser-fake-app-id");
 await payment.locator('[name="secret_key"]').fill("browser-fake-secret-key");
 await payment.locator('[name="password"]').fill("Browser-test-password-123");
 await payment.locator('[name="enabled"]').check();
 await payment.locator('button[type="submit"]').click();
 await page.locator("#notice").filter({hasText:"Cashfree settings saved."}).waitFor();
 assert.equal(await payment.locator('[name="secret_key"]').inputValue(),"");
 assert.match(await page.locator(".settings-gateway-state").innerText(),/Configured/);
 const exposed=await (await vp.request.get(base+"/api/v1/public-settings")).text();
 assert.doesNotMatch(exposed,/browser-fake-/);
 await bp.goto(base+"/live/#promote/"+br.id);
 await bp.locator(".l-sponsor-home").waitFor();
 assert.match(await bp.locator(".l-sponsor-home").innerText(),/Cashfree/);
 assert.deepEqual(bizErrors,[]);
 await visitor.close();await biz.close();
 console.log("Production browser smoke passed: public homepage, detail, guest visit, admin authentication, draft creation, review/publish, dynamic SEO and refreshed homepage.");
}finally{await browser.close();}
