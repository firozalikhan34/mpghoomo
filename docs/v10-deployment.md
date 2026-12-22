# V10 server deployment (Ubuntu 24.04 / existing Civo VM)

V10 adds a real FastAPI service and a database-connected **/live/** app. GitHub Pages remains an offline preview. Existing editorial homepage, V9 guides and rule-based Ghoomo AI remain static; production staging redirects legacy account routes to the live workspace. New published records are visible in the live catalog, not yet in every old static homepage section or SEO page. No public site is silently converted to demo authentication when the API is unavailable.

## 1. Install and configure
Clone the repository to /opt/mpghoomo, use a dedicated service user named mpghoomo, and choose an unused internal port (example 8015). Create a MySQL 8 database named mpghoomo with utf8mb4, a dedicated localhost DB account and a strong unique password. Do not reuse another project's database or grant global privileges. Create a Python 3.12 venv and install backend/requirements.txt. Copy backend/.env.example to /etc/mpghoomo/backend.env, owner root:mpghoomo, mode 0640. Set APP_ENV=production, the real HTTPS APP_ORIGIN without trailing slash, DATABASE_URL (URL-encode password), COOKIE_SECURE=1 and APP_SECRET generated with openssl rand -hex 32. Keep secrets out of the repository.

From repository root, using that protected environment, execute:
```bash
. .venv/bin/activate
set -a
. /etc/mpghoomo/backend.env
set +a
python -m backend.manage migrate
python -m backend.manage seed
python -m backend.manage admin
```
migrate creates missing schema tables and, since V11.16, idempotently links previously SMS-verified business mobiles to their existing accounts. It does not infer login mobile numbers from public business contacts. seed adds 100 starter records as drafts, idempotently; it never overwrites or publishes. Admin creation is interactive; no default credentials or public admin registration. Run the CLI as the service user with permission to read the environment.

## 2. Stage only public files
```bash
node scripts/stage-web.mjs /var/www/mpghoomo/releases/v10 https://YOUR_DOMAIN/
```
Use a fresh output directory. Review files; point /var/www/mpghoomo/current to the release with a symlink. The staging script copies only browser assets, sets the production account route switch, rewrites canonical URLs, rebuilds static SEO pages and writes a root robots.txt. No backend or .env is served. The old admin URL redirects to live admin.

## 3. Start API and Nginx
Install deploy/mpghoomo.service under /etc/systemd/system, create the dedicated user if needed, confirm permissions, and run systemctl daemon-reload and systemctl enable --now mpghoomo. Use deploy/nginx.example.conf as a reference; configure DNS, get TLS via Certbot, choose the real domain, test nginx -t before reloading. Do not overwrite other Civo vhosts. The API binds only to loopback. Keep MySQL off the public internet. Check curl http://127.0.0.1:8015/api/v1/health and HTTPS /api/v1/health through Nginx. Use a daily timer/cron to run python -m backend.manage prune with the protected environment; back up the database including media. Keep OS/dependencies patched.

## 4. Test & launch gate
Run python -m pytest -q backend/tests and node --test tests/*.test.mjs. For MySQL tests set TEST_DATABASE_URL to a separate database ending in _test (tests drop its tables). Do not run against production. GitHub Actions configuration covers SQLite and MySQL. Test browser sign-in/sign-out, CSRF, role boundaries, upload, moderation, publish, referral and cross-device journal persistence. Review seed sources and media rights before publishing. Approve then publish destinations before linked records. Production security review, email verification/password reset, backup/restore drill, concurrency/load tests, privacy policy and actual deployment are launch prerequisites.

## Operational boundaries
- Opaque random session tokens stored hashed in DB, seven-day expiry; Argon2 password hashes, HttpOnly/Secure/SameSite Strict cookies, same-origin mutations, database-backed fixed-window auth limits. No public admin creation. Server audit rows and optimistic revision checks.
- Image files validated, resized and re-encoded JPEG; DB storage, 3 MB input/12 MP limit, contributor quota; unpublished images accessible only to owner/admin. External URLs are not server-fetched. Orphan image cleanup and larger object storage are later work.
- Account invite code attribution counts registrations, not verified conversions; no rewards. Optional aggregate events are not unique users and can be inflated; no third-party analytics or ads served. Ad records can be reviewed but not publicly delivered.
- Real account email ownership verification, password reset, account deletion, MFA, full legacy UI data migration, dynamic SEO regeneration from DB, business product catalog/contacts and creator portfolio subfeatures, live LLM, billing and ad delivery remain unfinished. No actual production server changes have been made by committing these files.
