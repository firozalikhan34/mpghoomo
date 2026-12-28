// Shared supported raster file selection. JFIF is a JPEG file, not a new codec.
export const IMAGE_ACCEPT="image/jpeg,image/jpg,image/pjpeg,image/jfif,image/x-jfif,image/x-jpeg,image/png,image/x-png,image/webp,image/x-webp,image/avif,image/avif-sequence,.jpg,.jpeg,.jfif,.png,.webp,.avif";
const types=new Map([
 ["image/jpeg","image/jpeg"],["image/jpg","image/jpeg"],["image/pjpeg","image/jpeg"],
 ["image/jfif","image/jpeg"],["image/x-jfif","image/jpeg"],["image/x-jpeg","image/jpeg"],
 ["image/png","image/png"],["image/x-png","image/png"],
 ["image/webp","image/webp"],["image/x-webp","image/webp"],
 ["image/avif","image/avif"],["image/avif-sequence","image/avif"]
]);
const extensions=new Map([["jpg","image/jpeg"],["jpeg","image/jpeg"],["jfif","image/jpeg"],["png","image/png"],["webp","image/webp"],["avif","image/avif"]]);
export function imageUploadType(file){
 if(!file)return "";
 const mime=String(file.type||"").split(";")[0].trim().toLowerCase();
 if(types.has(mime))return types.get(mime);
 // Some OS/browser combinations do not recognize .jfif or .avif.
 if(mime===""||mime==="application/octet-stream")return extensions.get(String(file.name||"").split(".").pop().toLowerCase())||"";
 return "";
}
export const isImageUpload=file=>!!imageUploadType(file);
export function checkedImageType(file){
 const mime=imageUploadType(file);
 if(!mime)throw Error("Choose a JPG, JPEG, PNG, WebP, AVIF or JFIF image.");
 return mime;
}
export function normalizedImageBlob(file){
 const mime=checkedImageType(file);
 return file.type===mime?file:file.slice(0,file.size,mime);
}
