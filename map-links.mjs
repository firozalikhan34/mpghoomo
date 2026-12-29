// Google Maps URL links, no API key, client-side search by place name.
export const coordinatePair=(lat,lon)=>typeof lat==="number"&&typeof lon==="number"&&Number.isFinite(lat)&&Number.isFinite(lon)&&Math.abs(lat)<=90&&Math.abs(lon)<=180;
export const hasCoordinates=p=>!!p&&coordinatePair(p.lat,p.lon);
export function placeQuery(p){
 const parts=[p.name_en||p.title||p.name||p.location,p.city,p.district,"Madhya Pradesh","India"];
 return [...new Set(parts.map(v=>String(v??"").trim()).filter(Boolean))].join(", ");
}
export const googleSearch=query=>"https://www.google.com/maps/search/?api=1&query="+encodeURIComponent(query||"Madhya Pradesh, India");
export const googleDirections=(p,from)=>"https://www.google.com/maps/dir/?api=1&destination="+encodeURIComponent(hasCoordinates(p)?p.lat+","+p.lon:placeQuery(p))+(Array.isArray(from)&&coordinatePair(...from)?"&origin="+encodeURIComponent(from.join(",")):"");
