# Operations & observability
- Liveness: /ManusAsync/api/health/ (process); readiness: /ManusAsync/api/ready/ (database connectivity). No secrets in responses.
- Track internal API latency separately from upstream provider latency; 20 concurrent users / p95 <= 500 ms is initial local benchmark goal, not production SLO proof.
- Correlation ID is returned on API responses. Audit records metadata only, not prompts, credentials or raw key.
- Keep worker and HTTP process independent. Ambiguous upstream dispatch stays unknown and must not be automatically repeated. Inspect task state and usage separately.
- Monitor pending/failed/unknown tasks, worker leases, database backups, private artifact disk usage and webhook failures. External monitoring/alerting on staging remains to configure.
- Re-run benchmark only in dedicated local disposable PostgreSQL database named manusasync_benchmark. Do not benchmark live provider or production database.

- Run the read-only `python manage.py manus_status` command in the authorized operator environment for aggregate queue state/age, expired leases, artifact counts/bytes/free disk and webhook delivery counts. It does not send network traffic or report prompts, IDs or credentials. Alerts and dashboards must be connected on the destination separately.

- `retention_report` provides only aggregate counts at the proposed per-class thresholds. It does not delete or modify anything, and "old" is not "eligible for deletion".
- `purge_artifacts --days 90 --limit 100` reports eligible count, batch size/bytes and a candidate hash. Apply requires explicit policy/restore gates plus matching --expected-plan and identical days/limit, never from the maintenance loop. It conservatively holds artifacts linked to unresolved tasks. An interrupted apply requires inspection and a fresh plan. Filesystem and DB operations are not one atomic resource transaction; backups and restore verification remain essential.
