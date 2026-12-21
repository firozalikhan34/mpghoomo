// Never flash the crawler-only HTML during an interactive page load.
const root=document.querySelector("#app");
import("./app.mjs").catch(error=>{
 console.error("MPGhoomo startup",error);
 const status=root?.querySelector("[data-startup-status]");
 if(status)status.textContent="Unable to open the explorer. Please reload or read the destination guides below.";
});
