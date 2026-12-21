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
