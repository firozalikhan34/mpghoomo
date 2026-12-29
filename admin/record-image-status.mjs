// A configured cover is not a guarantee that a third-party host is online.
// Local illustration fallbacks are deliberately not treated as photographs.
const safeImage=value=>typeof value==="string"&&(/^https:\/\/[^\s<>"']+$/i.test(value)||/^\/api\/v1\/media\/[a-f0-9]{32}$/.test(value));
export function recordImageStatus(record){
 const draft=!!(typeof record.data?.mediaId==="string"&&/^[a-f0-9]{32}$/.test(record.data.mediaId)||safeImage(record.data?.image));
 if(record.published&&typeof record.published_image!=="string")return {label:"Unknown",tone:"draft",detail:"Update the backend to check the public image."};
 if(record.published&&safeImage(record.published_image))return {label:"Image added",tone:"approved",detail:!draft?"Live image; current draft has no image.":"Cover image configured on the live post."};
 if(draft)return {label:"Draft only",tone:"review",detail:"Image is in the draft; publish to show it on the website."};
 return {label:"Missing image",tone:"rejected",detail:"No cover image is configured."};
}
