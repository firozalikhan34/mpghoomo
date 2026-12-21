# District photographs — V11.4

The new district catalogue originally omitted images. This release covers all 54 new destination IDs in a separate, reusable photo manifest: 42 have specifically selected Wikimedia Commons file titles (57 selected files); 12 have narrowly scoped candidate searches. A search match is NOT a verified photograph. Review each source file's actual subject and its attribution before publishing.

## Apply to the existing Civo database

Run the normal deployment command first:

    deploy-mpdekho

Then, once the district catalog is published:

    cd /opt/mpghoomo && sudo -u mpghoomo bash -c 'set -a; source /etc/mpghoomo/backend.env; set +a; exec .venv/bin/python -m backend.manage publish-district-photos'

The CLI asks for an existing administrator email. It fetches the original Commons file metadata, permits CC BY, CC BY-SA and CC0 with recognized license URLs, rejects unclear credits, restrictions, unsupported images, unmatched location candidates and bad downloads, and prints the resulting file links. Inspect them, especially entries marked REVIEW CANDIDATE, before typing PUBLISH. Append --exact-only to skip the search candidates entirely. No database writes occur during network preparation. It rechecks unchanged published destination state under row lock, adds optimized JPEG bytes to the existing media table, publishes cover and gallery records with audit history and does not overwrite existing covers, user-owned records or unpublished edits. Repeat execution skips populated covers.

The original tourism sources remain separate from photo file sources. The public site serves local image bytes via /api/v1/media/{id}; cards, detail galleries and SEO pages include credit, license and source information. JPEG resizing/re-encoding is disclosed. CC BY-SA derivatives remain under their original license. No paid API, arbitrary scraping or Google Images hotlinks. The 54 IDs represent targets, not a guaranteed number of successful downloads. Review the CLI's missing-photo report and add operator-owned or permission-cleared photos using the Admin image fields where Commons has no match. Harda district's website requires permission before reusing its photos; it is not a free image source.

No Civo SSH access is available from this development environment, so live Commons download and DB import must be run on the server. Network, license and file availability may change. Regression tests use offline synthetic test image bytes only; those are never imported as production photos.
