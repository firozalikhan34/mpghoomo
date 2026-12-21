# District catalog V1 — 55 districts (2026-12-21)

This adds 54 destinations, 89 linked attraction notes and 54 practical visit guides (197 new records), covering all 55 MP districts together with the original 12 destinations. Each destination has a primary source and approximate location reference, Hindi name and summary, district/category and original editorial copy. Distances are straight-line estimates from locality/landmark/park reference points, not road routes or exact gates. District sources and coordinate sources are kept separately; many locality references use Mapcarta (underlying OpenStreetMap, Wikidata and GeoNames data). No new photographs are imported: verify image rights and location before adding them. Current opening hours, fees, road conditions and visitor access are not certified.

## Production rollout

1. Run `deploy-mpdekho` to install the current release.
2. From /opt/mpghoomo run `sudo -u mpghoomo bash -c 'set -a; source /etc/mpghoomo/backend.env; set +a; exec .venv/bin/python -m backend.manage publish-district-catalog'`.
3. Enter an active admin email, review the printed records/source links, then type PUBLISH. The command previews via rollback, then imports and publishes missing records in one transaction with audit history. Existing IDs, admin edits, user records, photos, bookings and settings are not overwritten. Children require a published matching parent. Repeat execution skips existing rows; it does not reset the database. Refresh the browser. The original starter should already be published for all-district coverage.

Nearby discovery requests a fresh high-accuracy device position, displays estimated nearby town and device-reported accuracy, rejects accuracy worse than 5 km and offers manual starting points. Sirali, Harda, Khirkiya, Handia, Charuwa, Makdai and Nemawar are explicit choices; all published destinations are also options. It filters by 100 km radius and shows up to 12 ranked places, rather than filling a local list with remote locations. Browser/OS coordinates may still be wrong even when reported accuracy looks good; select the actual town in that case. Coordinates are not transmitted to the backend.

The district selector filters published destinations, and dynamic SEO pages include source links and visit guidance. No paid API or map service is required. Catalog coverage is an initial editorial collection, not an exhaustive inventory or ranking of every tourist attraction.
