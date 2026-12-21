export function makeProfile(input) {
  const name=String(input.name||"").trim().slice(0,70);
  const email=String(input.email||"").trim().toLowerCase().slice(0,120);
  const district=String(input.district||"").trim().slice(0,70);
  const style=String(input.style||"").trim().slice(0,50);
  const social=String(input.social||"").trim().slice(0,240);
  if(!name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || !district || !style) throw new Error("Complete your name, email, district and creative direction.");
  if(social){let u;try{u=new URL(social)}catch{throw new Error("Enter a valid public social link.");}if(u.protocol!=="https:"&&u.protocol!=="http:")throw new Error("Use an http or https social link.");}
  return {name,email,district,style,social};
}

export function initials(name) {return String(name||"Creator").trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]?.toUpperCase()||"").join("")||"C";}

export function creativeBrief(style,district) {
  const ideas={"Visual storyteller":"Frame a familiar place from an unexpected angle. Open with a wide establishing shot, then find three intimate details.","Travel vlogger":"Begin with a question, follow the journey, and end with one practical tip for your audience.","Culture & heritage":"Choose a local story, confirm its historical context, and let the people and architecture carry the narrative.","Nature explorer":"Capture the landscape respectfully, verify access and seasonal conditions, and show the quieter details.","Local discovery":"Find a small, overlooked experience. Ask a local person what makes it special and credit their perspective."};
  return {title:"A different side of "+(district||"Madhya Pradesh"),body:ideas[style]||ideas["Local discovery"],note:"Illustrative, rule-based concept preview. No AI service or live data is connected."};
}

export function normalizeRoute(hash,hasSession) {const key=String(hash||"").replace(/^#\/?/,"").split("?")[0];if(["dashboard","profile","portfolio","content","collaborations"].includes(key))return hasSession?key:"login";return key==="login"||key==="register"?key:hasSession?"dashboard":"register";}
