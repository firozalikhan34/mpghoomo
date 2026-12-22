// Firebase phone auth is initialized only on explicit OTP request.
import {request} from "./client.mjs";
const version="11.10.0";
let sdkPromise=null;
async function sdk(){
 if(!sdkPromise)sdkPromise=(async()=>{
  const config=await request("/auth/phone-config");
  const [app,auth]=await Promise.all([import("https://www.gstatic.com/firebasejs/"+version+"/firebase-app.js"),import("https://www.gstatic.com/firebasejs/"+version+"/firebase-auth.js")]);
  const instance=app.initializeApp(config,"mpghoomo-mobile");
  const service=auth.initializeAuth(instance,{persistence:auth.inMemoryPersistence});
  service.languageCode="en";
  return {auth,service};
 })().catch(e=>{sdkPromise=null;throw e;});
 return sdkPromise;
}
const proofs=new WeakMap();
export const phoneMarkup=({required=true,configured=true}={})=>!required&&!configured?'<section class="l-otp" data-otp-optional><p class="l-kicker">02 / OPTIONAL MOBILE VERIFICATION</p><h3>Mobile verification · Optional for testing</h3><p>SMS is not configured. You may create a business account and submit listings for admin approval now. Verify your mobile before accepting bookings and merchant transactions.</p></section>':'<section class="l-otp"><p class="l-kicker">02 / VERIFY YOUR MOBILE</p><h3>Mobile OTP · मोबाइल सत्यापन</h3><p class="l-small">'+(required?"Required for business accounts.":"Optional for listing tests; verification is required before accepting bookings and merchant transactions.")+' Firebase sends an SMS to your Indian mobile number. Your number is processed by Google for authentication and abuse prevention; it is not published as your business contact.</p><label class="l-check"><input type="checkbox" data-otp-consent> I agree to mobile verification and SMS processing.</label><label>Indian mobile number<div class="l-phone-row"><span>+91</span><input type="tel" inputmode="numeric" autocomplete="tel-national" maxlength="10" pattern="[6-9][0-9]{9}" data-otp-mobile placeholder="10-digit mobile number"></div></label><div data-otp-captcha></div><button class="l-outline" type="button" data-otp-send>Send OTP</button><div data-otp-code-box hidden><label>6-digit OTP<input type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" data-otp-code></label><button type="button" class="l-btn" data-otp-confirm>Verify OTP</button></div><p class="l-small" data-otp-status role="status">'+(required?"Mobile verification is required before registration.":"You can skip OTP and continue registration.")+'</p></section>';
export function phoneToken(form){return proofs.get(form)?.token||"";}
export function initPhone(form){
 if(!form)return;
 const q=s=>form.querySelector(s),mobile=q("[data-otp-mobile]"),consent=q("[data-otp-consent]"),send=q("[data-otp-send]"),confirm=q("[data-otp-confirm]"),box=q("[data-otp-code-box]"),status=q("[data-otp-status]"),container=q("[data-otp-captcha]");
 if(!mobile)return;
 let confirmation=null,verifier=null,lastSend=0,working=false,verifiedNumber="",generation=0;
 const report=s=>{if(form.isConnected)status.textContent=s;};
 function invalidate(){generation++;confirmation=null;verifiedNumber="";proofs.delete(form);box.hidden=true;try{verifier?.clear();}catch{}verifier=null;container.replaceChildren();}
 mobile.addEventListener("input",()=>{invalidate();report("Verify the updated number.");});
 consent.addEventListener("change",()=>{if(!consent.checked){invalidate();report("Consent is required for OTP.");}});
 send.addEventListener("click",async()=>{
  if(working)return;if(!consent.checked){report("Please consent to mobile verification.");return;}
  if(!/^[6-9]\d{9}$/.test(mobile.value.trim())){report("Enter a valid 10-digit Indian mobile number.");return;}
  if(Date.now()-lastSend<60000){report("Wait 60 seconds before requesting another OTP.");return;}
  invalidate();const seq=generation,number="+91"+mobile.value.trim();
  working=true;send.disabled=true;report("Connecting to Firebase…");
  try{const {auth,service}=await sdk();if(!form.isConnected||seq!==generation)return;
   verifier=new auth.RecaptchaVerifier(service,container,{size:"normal"});report("Complete the security check to receive an OTP.");
   await verifier.render();const result=await auth.signInWithPhoneNumber(service,number,verifier);
   if(!form.isConnected||seq!==generation)return;confirmation=result;verifiedNumber=number;lastSend=Date.now();box.hidden=false;report("OTP requested. Enter the code received on your mobile.");q("[data-otp-code]").focus();
  }catch(e){if(seq===generation){invalidate();report(e?.code==="auth/too-many-requests"?"Too many OTP requests. Try again later.":e?.status===503?e.message:"OTP could not be sent. Check the number, Firebase setup and security challenge.");}}
  finally{working=false;send.disabled=false;}
 });
 confirm.addEventListener("click",async()=>{
  if(working||!confirmation)return;const code=q("[data-otp-code]").value.trim();
  if(!/^\d{6}$/.test(code)){report("Enter the six-digit OTP.");return;}
  const seq=generation;working=true;confirm.disabled=true;
  try{const result=await confirmation.confirm(code);const token=await result.user.getIdToken(true);
   if(form.isConnected&&seq===generation&&consent.checked&&verifiedNumber==="+91"+mobile.value.trim()){proofs.set(form,{token});report("OTP verified. Submit your registration to complete server verification.");box.hidden=true;}
   const {auth,service}=await sdk();await auth.signOut(service);
  }catch(e){report("OTP invalid or expired. Check the code or request another OTP.");}
  finally{working=false;confirm.disabled=false;}
 });
}
