import {chromium} from "playwright";
import assert from "node:assert/strict";
const base=process.env.BROWSER_BASE_URL||"http://127.0.0.1:8765";
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:1365,height:900}});
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 for(const path of ["/app.mjs","/discovery.mjs","/admin/entry.mjs","/live/client.mjs"]){const r=await page.request.get(base+path);assert.equal(r.status(),200,path);assert.match(r.headers()["content-type"],/^(application|text)\/javascript\b/,path);assert.equal(r.headers()["x-content-type-options"],"nosniff",path);}
 const empty=await browser.newPage();await empty.route("**/api/v1/catalog",async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,records:[]}});});await empty.goto(base+"/");await empty.locator(".mp-empty-hero").waitFor();assert.equal(await empty.locator(".mp-tile").count(),0);assert.equal(await empty.locator(".mp-reading-room").count(),1);await empty.close();
 await page.goto(base+"/");await page.locator(".mp-hero").waitFor();assert.match(await page.locator(".d-hero-label").innerText(),/Test heritage village/);assert.equal(await page.locator(".mp-tile").filter({hasText:"Kalakund"}).count(),0);
 await page.goto(base+"/#place/browser-place");await page.locator(".v4-root").waitFor();assert.match(await page.locator("#v4-attractions").innerText(),/Test attraction/);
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
 console.log("Production browser smoke passed: public homepage, detail, guest visit, admin authentication, draft creation, review/publish, dynamic SEO and refreshed homepage.");
}finally{await browser.close();}
