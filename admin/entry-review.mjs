import {E,placeFields,readPlace,bindMap} from "../entry-form.mjs";
import {request} from "../live/client.mjs";
const safePhoto=p=>/^[a-f0-9]{32}$/.test(p.id)&&p.url==="/api/v1/media/"+p.id;
export function reviewEntry(r){
 const photos=r.photos.filter(safePhoto),d=r.approved_place||r.place,editable=r.status==="review";
 const status=r.status==="review"?"Pending verification":r.status==="published"?"Published":"Not approved";
 const details='<section class="panel entry-private"><p class="kicker">PRIVATE · ADMIN ONLY</p><h2>Contributor & visit</h2><div class="entry-grid">'+[["Name",r.contact_name],["Email",r.contact_email],["Mobile (self-reported)",r.contact_phone],["Date visited",r.visited_on],["Public photo credit",r.public_credit],["Consent version",r.consent_version]].map(([k,v])=>'<div><small>'+E(k)+'</small><strong>'+E(v||"—")+'</strong></div>').join("")+'</div><p>Do not copy private contact details into the public description or review note.</p></section>';
 const media='<section class="panel"><h2>Submitted photographs</h2><p>Open each original submitted image. Check that the place matches and the contributor has permission. Unselected photographs will not be published.</p><div class="entry-review-photos">'+(photos.map((ph,i)=>'<article><a href="'+E(ph.url)+'" target="_blank" rel="noopener noreferrer"><img src="'+E(ph.url)+'" alt="Submitted photograph '+(i+1)+'" loading="lazy"></a><p>Photo '+(i+1)+'</p>'+(editable?'<label class="entry-photo-check"><input type="checkbox" name="photo_ids" value="'+E(ph.id)+'" checked> Publish photo</label><label class="entry-photo-check"><input type="radio" name="cover_id" value="'+E(ph.id)+'" '+(i===0?'checked':'')+' required> Use as cover</label>':"")+'</article>').join("")||"<p>No photographs retained.</p>")+'</div></section>';
 if(!editable)return details+media+'<section class="panel"><h2>Decision: '+E(status)+'</h2><p>'+E(r.note)+'</p>'+(r.published_id?'<a class="btn outline" href="../#place/'+E(r.published_id)+'" target="_blank" rel="noopener">Open public destination ↗</a>':"")+'</section>';
 const source=d.source||r.map_url;
 return details+'<form id="entry-review" class="entry-review-form" data-id="'+E(r.id)+'">'+media+'<section class="panel"><h2>Review public destination</h2><p>Correct the name, category, location, text and supporting reference before approval. A coordinate map is not proof of a place’s identity; verify the details using photographs and independent/local evidence.</p>'+placeFields({...d,source},true)+'</section><section class="panel"><h2>Editorial decision</h2><label class="entry-photo-check"><input type="checkbox" name="verified" required> I have checked the real place, district, public access, supporting evidence, photographs and rights, and removed private or unsafe information from the public fields.</label><label>Review note (visible to contributor)<textarea name="note" rows="4" minlength="3" maxlength="500" required placeholder="Reason for approval or rejection"></textarea></label><div class="actions"><button class="btn" type="submit" value="published">Approve &amp; publish destination</button><button class="btn outline" type="submit" value="rejected" formnovalidate>Reject entry</button></div><p class="small">Publication creates a real destination and approved gallery records. This decision cannot be replayed; use the content editor for subsequent edits or archive.</p></section></form>';
}
export function bindReview(form){if(form)bindMap(form);}
export async function submitReview(form,decision){
 const note=form.elements.note.value.trim();
 if(note.length<3)throw Error("Enter a review note of at least three characters.");
 if(decision==="rejected"){if(!confirm("Reject this entry? Unpublished private photos will be removed."))return null;return request("/admin/entries/"+form.dataset.id,{method:"PUT",data:{status:"rejected",note}});}
 const ids=[...form.querySelectorAll('input[name="photo_ids"]:checked')].map(x=>x.value),cover=form.elements.cover_id?.value;
 if(!ids.length||!ids.includes(cover))throw Error("Select at least one photo and a cover among the selected photos.");
 if(!form.elements.verified.checked)throw Error("Confirm that the entry has been verified.");
 if(!confirm("Publish this reviewed destination and selected photographs to MPGhoomo?"))return null;
 return request("/admin/entries/"+form.dataset.id,{method:"PUT",data:{status:"published",note,place:readPlace(form),photo_ids:ids,cover_id:cover,verified:true}});
}
