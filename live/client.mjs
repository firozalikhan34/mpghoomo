export const API="/api/v1";
export async function request(path,{method="GET",data,body,type,signal}={}){
 const headers={Accept:"application/json"};
 if(data!==undefined){headers["Content-Type"]="application/json";body=JSON.stringify(data);}else if(type)headers["Content-Type"]=type;
 const response=await fetch(API+path,{method,headers,body,signal,credentials:"same-origin",cache:"no-store",redirect:"error"});
 let result;try{result=await response.json();}catch{throw Error("Backend response unavailable.");}
 if(!response.ok){const error=Error(typeof result.detail==="string"?result.detail:"Check the submitted fields.");error.status=response.status;throw error;}return result;
}
export async function online(){try{const v=await request("/health");return v.status==="ok"&&v.version==="10.0";}catch{return false;}}
