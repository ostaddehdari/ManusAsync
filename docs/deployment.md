# Deployment candidate — staging only
The target base path is /ManusAsync/. Server assignment and runner registration must be confirmed in the private deployment center; do not assume that a runner for another project is authorized. Docker compose uses a dedicated project name, volume namespace, loopback port, and network. No site-wide Nginx changes are included.

1. Allocate authorized test runner; inventory free space, Docker Compose version, port conflicts and current TLS/proxy. Use a new checkout at a verified source SHA.
2. Store a protected env file outside Git with unique Django secret, database password, allowed hosts, trusted HTTPS origin, public URL and optional encryption key. Live provider and webhook remain disabled.
3. Run central install.sh with staging approval. It validates config, starts isolated database, requires complete backup before migrations when data exists, runs migration, starts backend/worker/web and performs local readiness check.
4. Assign TLS reverse proxy only in designated staging site and forward /ManusAsync/ without changing other sites. Proxy must replace untrusted forwarding headers; loopback gateway only. Test readiness and CSRF login, admin create user, quota, file permissions, browser/mobile and Swagger over TLS.
5. Use protected account setup (Django createsuperuser) in staging; do not embed password. Mock and live provider acceptance are separate. The compose candidate deliberately does not enable live calls.
6. Backup and restore to a separate staging DB. Keep rollback checkout/image and backup; no docker prune, volume deletion or data loss.

Current status: source, PostgreSQL restore and Docker candidate/rollback verified in disposable GitHub-hosted CI. Registered dedicated remote runner and destination staging remain unavailable. No claim of remote staging deployment. See final-acceptance-fa.md.

The isolated Compose candidate enables `MANUS_OFFLINE_STAGING=1` without
DEBUG or TESTING so synthetic accounts can execute using production cookie settings.
This setting is incompatible with MANUS_LIVE_ENABLED=1 and is never intended for
production. Quarantine scanning requires the separate operator-managed socket or CLI engine
described in artifact-scanning.md.

The optional artifact-maintenance profile is off by default; follow artifact-scanning.md and stop it
before snapshots or rollback. Source `deploy/staging_probe.py` checks the exact scoped route,
SPA asset/deep-link, JSON service identity and anonymous API access (no login or upstream calls).
Run it first at loopback, then at the explicitly authorized HTTPS endpoint. CI also verifies an artifact
tar restore in a separate disposable volume against the restored DB hash alongside image rollback.

### Authenticated disposable acceptance

The CI container rehearsal includes a loopback-only TLS reverse proxy
(`https://localhost:18443/ManusAsync/`) with a generated disposable certificate
trusted explicitly by the fixture client. It tests local synthetic identities,
CSRF, secure cookies, tenant isolation, disabled live-provider gate, mock worker,
idempotency and events, media integrity, upload quarantine/scanner verdicts,
attachment follow-up, owner ZIP and authentication after prior/candidate image
transitions. The optional CLI scanner container uses a harmless local signature,
and the retention maintenance dry-run must preserve an aged synthetic file.
Neither the certificate nor synthetic credential files are exported. Inspect
the CI result for the exact revision; this rehearsal cannot accept the remote
host, public TLS, actual provider, operational signatures or retention policy.
