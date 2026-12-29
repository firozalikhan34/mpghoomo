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
