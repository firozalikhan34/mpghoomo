# V8 backend handoff

The standalone static admin sandbox does not control the public site. It exports version 1 JSON with records and local review history. Do not import local preview approvals as verified production approvals.

## Backend requirements
- Server-side authentication and administrator role checks; public-read, creator/business-write and review permissions must be separated.
- Typed database tables with foreign keys, unique IDs, immutable server audit events, ownership checks and separate private account data. Validate all submitted fields server-side. Never trust local storage.
- Draft/review/approved/rejected/archived review workflow; separate live publication state and revision history. Preserve previous live version until authorized publish.
- Media file validation, size limits, safe storage, rights attribution and image processing. Do not proxy arbitrary URLs without SSRF controls.
- Ads: verified advertiser and landing page, clearly labelled placement, server-side schedule, privacy-aware reporting. No billing in initial launch.
- AI retrieval: published source-grounded records with provenance and dates; do not invent current travel conditions. Keep API keys server-side.
- Test access controls, moderation transitions, migration, mobile UI and error handling before launch.
