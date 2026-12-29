import test from "node:test";
import assert from "node:assert/strict";
import {eventPath,renderEvents} from "../events.mjs";
test("homepage events link to indexable internal detail pages",()=>{
 const event={id:"mandu-festival-2026",title:"Mandu Festival",enabled:true,status:"ongoing",start_date:"2026-12-29",end_date:"2027-01-01",location:"Mandu",description:"Music",source_url:"https://example.org/official"};
 const html=renderEvents([event]);
 assert.equal(eventPath(event.id),"/guides/events/mandu-festival-2026/");
 assert.ok(html.includes('href="/guides/events/mandu-festival-2026/"'));
 assert.ok(html.includes('href="/guides/events/"'));
 assert.ok(!html.includes(event.source_url));
 assert.equal(renderEvents([{...event,status:"completed"}]),"");
 assert.equal(renderEvents([{...event,enabled:false}]),"");
});

test("homepage accepts uploaded event media and labels destination context",()=>{
 const event={id:"mandu-festival-2026",title:"Mandu Festival",enabled:true,status:"ongoing",start_date:"2026-12-29",end_date:"2027-01-01",location:"Mandu",description:"Music"};
 const local="/api/v1/media/"+"a".repeat(32);
 assert.ok(renderEvents([{...event,image_url:local}]).includes('src="'+local+'"'));
 const contextual=renderEvents([{...event,image_url:"https://example.org/photo.jpg",image_kind:"destination",image_credit:"Photographer",image_source:"https://example.org/source",image_license_url:"https://creativecommons.org/licenses/by-sa/4.0/"}]);
 assert.ok(contextual.includes("Destination photo (not the festival itself)"));
 assert.ok(!contextual.includes("CC BY-SA 4.0"));assert.ok(!contextual.includes("<figcaption>"));
 assert.ok(renderEvents([event]).includes("MPGHOOMO / EVENT GUIDE"));
});
