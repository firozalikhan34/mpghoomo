// GitHub Pages stays a demo. The deployment staging script enables real accounts.
export const LIVE_MODE=false;
export function liveRoute(hash){const key=String(hash||"").replace(/^#\/?/,"").split("?")[0];
 if(["register","login","dashboard","profile","portfolio","content","collaborations"].includes(key))return key==="register"?"register/creator":key==="login"?"login":"workspace";
 if(key==="traveler")return "register/traveler";
 if(key==="business")return "register/business";
 if(key.startsWith("business/"))return "workspace";
 if(key==="creators"||key.startsWith("creator/"))return "browse/creators";
 if(key==="local-businesses"||key.startsWith("shop/"))return "browse/businesses";
 return "";}
