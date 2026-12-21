# MPGhoomo — Creator Studio

MP-first tourism ecosystem, beginning with the creator experience.

## Phase 1: UI-only preview

- Responsive, custom creator registration in three steps.
- Demo login and session-local creator profile, with editable dashboard identity.
- Original vector Narmada-inspired heritage artwork, compass brand, responsive motion and reduced-motion support.
- AI Creative Compass: clearly labeled, deterministic concept preview; no external API or live AI.
- No backend, database, passwords, real authentication, publishing, payments, business or tourist modules.
- No external runtime dependencies or image services.

## Run locally

From repository root:

```sh
python -m http.server 8080
```

Open http://localhost:8080/. Use sample details only. To reset demo state, choose Exit preview.

## GitHub Pages preview

In repository Settings > Pages, choose Deploy from a branch, branch main, folder / (root), then Save. Once GitHub deploys, the project URL is https://firozalikhan34.github.io/mpghoomo/ . The UI uses relative assets and hash-based navigation to work under a repository subpath. Pages must be enabled by a repository administrator if it is not already configured.

## Tests

With Node.js 20+:

```sh
node --check app.mjs
node --check core.mjs
node --test tests/core.test.mjs
```

Manual browser QA: registration (required fields, back/continue, review), sample dashboard, profile editing, refresh in same session, sign-out, mobile navigation, creative compass dialog, keyboard navigation and reduced-motion setting.

## Project decisions

UI before backend. Keep the creator scope provisional until approved. Preserve free access and community-first growth. Do not add paid workflows or other modules without explicit direction. Demo profile data is session storage only; never use real credentials in this preview.


## Public discovery V2
The root now opens the public, ungated tourism homepage. Hash routes: #explore, #nearby, #top, #hidden, #heritage, #reels, #place/<id>, #saved, #business, #traveler. Creator UI remains available at #register, #login, #dashboard and #profile. Search, category filters, approximate nearby ordering and local saved places are frontend-only. The optional visitor invite appears after 18 seconds once per browser session; no location request is made until a user clicks. Business and visitor registration are UI previews. Photos and videos are sourced and credited; live media availability depends on providers. Run `node --test tests/*.test.mjs`.


## V3 — Ghoomo Dil Se
A redesigned public homepage: arched photo collage, original MP-inspired nature/weaving artwork, interactive Ghoomo Compass with mood-based location-aware recommendations and share links, distinct non-repeating editorial destination collections, hidden-gem postcards, terracotta heritage gallery and creator-film strip. Search results display when requested; existing registration, nearby, saved places and creator UI remain intact. Compass is a rule-based concept preview, not a connected AI service. Media is still sourced from the original catalog. Run `node --test tests/*.test.mjs`.


## V4 — Destination Journal
All 12 catalog destinations have a data-driven detail experience, mobile-friendly sticky section navigation, original MP-inspired passport visuals, attraction checklists and visited/saved places, source-linked local business directory with categories, facility verification statuses, creator videos, route/source links and nearby destinations. The business link prefills the selected destination. Ten starter business/craft listings come from public MP Tourism pages; they are external listings, not MPGhoomo members or live availability. The Ghoomo Guide is a bilingual keyword-based catalog preview, with explicit unknown-data responses. All personal journey data is local to the device. No backend or paid features. Run `node --test tests/*.test.mjs`.


## V4.1 — Visual Destination Journey
Kalakund has seven source-linked views: creator thumbnail, nearby landscape photos and a 1916 railway postcard. Regional views and the archive are labeled, and the food example is not a Kalakund shop photo. Reusable hero slideshow, arrows, pause, thumbnail selection, horizontal touch swipe, photo-story grid, full-screen dialog, keyboard controls and illustrated attraction/business cards. Patalpani and Choral also get curated galleries. Other destinations use their own existing cover with honest illustrated attraction fallback until curated photos are available. Passport, guide, search, business filters and creator studio are preserved. Photos are credited, lazy-loaded where appropriate, and display a clear unavailable state on error. Run `node --test tests/*.test.mjs`.


## V5 — Local Business Ecosystem
A free browser-local business profile can be created without authentication. Any village/town and district can be typed, with optional destination linkage. Routes: #business, #business/dashboard, #business/profile, #business/catalogue, #local-businesses, #shop/<id>, #shop/demo-kalakund (fictional sample). Profile editor includes optional photo, hours, address, public business contact, and a bilingual template-based listing writer. Create/edit/delete up to 12 products/services with optional prices, availability and compressed local images. The local visibility switch exposes the preview in the local directory and linked destination on this browser only; external source entries stay separate. No real accounts, public publishing, enquiries, payment or fabricated analytics. Use sample details. Run `node --test tests/*.test.mjs`.


## V6 — Creator & Influencer Ecosystem
Existing registration and sign-in simulation are retained. Creator Studio adds #portfolio, #content and #collaborations. Edit a session-local portfolio, avatar, bio, languages and additional social profile; add/edit/hide/remove up to 20 YouTube or Instagram video links with destination tags and optional template-based Hindi/English captions. Portfolio and individual story visibility both control public preview appearance. #creators and #creator/<id> provide discovery, source-creator credits and a session-only portfolio; visible stories appear on the home reel strip and tagged destination. Original YouTube links/embeds and external Instagram links are used, not hosted video. #business/collaborations lets a local test shop add up to 8 local briefs; creator interest and business review states remain in the same browser session. No actual collaboration messages, contracts, payments, public publishing or live analytics. Creator email is private to the simulated session; exiting clears creator workspace. Use sample data. Run `node --test tests/*.test.mjs`.


## V7 — Ghoomo AI Experience
Open #ai, #ai?q=<encoded request> or #ai?place=kalakund. Hindi, Hinglish and English local catalog matching recognises supported places, interests, origin, straight-line radius and 1–3 days. Optional browser speech recognition and geolocation require user action; use typing or a city instead if unavailable. Photo-led recommendations show matching reasons and source credits. Edit one main destination per day; automatic planning only adds a next place within 85 km straight-line of the previous stop. Use Maps to verify routes. One plan can be saved locally and copied; exact device location is not persisted. Selected places show source-linked businesses, local browser shop previews and original creator videos. No LLM, paid API, real booking, live price, crowd or availability claim. Run `node --test tests/*.test.mjs`.


## V8 — Super Admin Control Studio (frontend preview)
Open `/admin/` under the GitHub Pages project path. Standalone noindex UI: overview, review queue, destination/attraction/gallery drafts, local business and creator reviews, reel moderation, local ad campaign drafts, AI knowledge base, activity log and data settings. Starter records are derived from the existing catalog, galleries, external directory and featured videos. Approved status denotes local preview only, not real verification. Import same-browser business and active creator workspace submissions without copying registration email/contact fields. Draft → review → approved/rejected workflow, reopening and archival with reasons. Edits return records to draft; linked destination, source and media checks apply. Browser-only storage, versioned JSON export and reset. No real admin authentication, actual publication, live ad delivery, production database or AI integration. Use sample data only. Run `node --test tests/admin.test.mjs`.


## V9 — Organic discovery & growth
Public HTML guides are generated from the editorial starter catalog: `/destinations/`, 12 destination guides, `/guides/`, and six themed or starting-city collections. The homepage contains an HTML fallback and links to guides even without JavaScript. Canonical metadata, Open Graph/Twitter metadata, JSON-LD, breadcrumbs, related links and `sitemap.xml` use the current GitHub Pages project URL. Change `SITE_URL` in growth-core.mjs and the homepage canonical/social URLs when moving to a new domain. Run `node scripts/build-seo.mjs` after changing the catalog; the committed HTML is generated, not dynamically published from V8 drafts. Submit the sitemap in Search Console after deployment; project-path robots.txt is not authoritative at the hostname root. Indexing, rankings and rich results are not guaranteed.

The existing local passport is extended at #passport with stamps, district coverage and four badges; #postcard/<destination-id> provides original illustrated 1080×1350 PNG postcards with SVG fallback, direct guide sharing and WhatsApp sharing. No sign-in required. Native sharing and clipboard depend on browser support. Invite links use a locally generated anonymous code; the first incoming code can be stored in the recipient's browser session. No server-side referral tracking, rewards, monetization or analytics yet. Use existing visited data; no GPS verification. No paid API.


## V10 — Real backend foundation and live workspace
FastAPI + SQLAlchemy, MySQL 8 production configuration and SQLite development/test mode. See [deployment guide](docs/v10-deployment.md). The /live/ workspace requires a healthy same-origin /api/v1 service; GitHub Pages has no server and never collects real passwords. Server staging connects legacy account entry routes to live forms while preserving public discovery. Eight content modules use server draft/review/approve/publish with previous public revision preserved on edit; 100 starter records import as drafts. Includes account roles, media uploads, saved journeys, invite registrations and opt-in aggregate usage counters. Initial schema command, tests and Civo service/Nginx examples included. No production deployment or claims of successful CI execution are implied.


## V10.1 — Business type studios and mobile verification
Corrected Ghoomo AI banner spacing and business onboarding. 27 specific business types across seven category workspaces, required destination in new registrations, category-specific catalogue and real database-backed offer revisions. Firebase phone OTP is mandatory for business registration and business mutations (existing accounts must verify). See [configuration and rollout](docs/v10.1-business-firebase.md). The static preview does not claim to verify mobile numbers. Real SMS requires project configuration and HTTPS deployment.


## V10.2–V10.6 consolidated integration
The production public UI, original-design admin, dynamic SEO, community workflows, account security and category-specific business extensions are connected to the server. See [upgrade and remaining launch gates](docs/v10.2-integration.md). GitHub Pages remains a static preview; no production deployment is implied.


## V11
Booking calendar, direct-merchant hosted payment links, local ad invoices, Hindi UI, in-app notifications, account deletion, and deployment/backup/preflight tooling. See [V11 launch guide](docs/v11-launch.md). Live services require configuration and tests. Staff permissions and business document verification intentionally excluded.


## V11.1 — Trust pages and AdSense readiness
14 static and production policy/reading pages, private support inbox, terms acceptance, navigation/sitemap and Google verification hooks. See [review and launch guide](docs/v11.1-adsense-readiness.md). Actual Google approval, operator details and certified consent setup remain required.


## V11.5 — Submit Your Entry
Travelers can submit visited places with photos and coordinates, track moderation and see approved entries published. Admin verifies the private contribution before publishing. See [deployment and review workflow](docs/v11.5-place-entries.md).
