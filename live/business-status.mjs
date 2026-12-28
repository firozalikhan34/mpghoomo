// Listing review state and public visibility are separate.
export function businessStatus(r){
 if(r.status==="archived")return {label:"Archived",tone:"neutral",detail:"This business is hidden. Contact support if you need to reopen it."};
 if(r.published){
  if(r.status==="review")return {label:"Live · updates in review",tone:"live",detail:"Travelers can still see your current listing. Your changes are waiting for approval."};
  if(r.status==="rejected")return {label:"Live · changes requested",tone:"live",detail:"Your last approved listing is live. Please correct the requested changes."};
  if(r.status==="draft")return {label:"Live · unsent changes",tone:"live",detail:"Your last approved listing is live. Submit your updated business details."};
  return {label:"Live",tone:"live",detail:"Your business is visible to travelers."};
 }
 if(r.onboarding_ready&&r.onboarding_due)return {label:"Onboarding payment required",tone:"attention",detail:"Pay ₹249 once to submit this listing for review. Your details are saved."};
 if(r.status==="review")return {label:"Pending approval",tone:"pending",detail:"Our team is reviewing your business. No further action is needed right now."};
 if(r.status==="approved")return {label:"Approved · not yet live",tone:"pending",detail:"This is an older approval. An administrator needs to publish it once."};
 if(r.status==="rejected")return {label:"Changes requested",tone:"attention",detail:"Please update the details requested by our team and submit again."};
 return {label:"Complete business details",tone:"neutral",detail:"Add your contact details and photos, then submit for approval."};
}
export function canManageBusiness(user){return !!user.phone_verified||user.business_phone_required===false;}
