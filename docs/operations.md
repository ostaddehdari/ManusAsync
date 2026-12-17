# Operations & observability
- Liveness: /ManusAsync/api/health/ (process); readiness: /ManusAsync/api/ready/ (database connectivity). No secrets in responses.
- Track internal API latency separately from upstream provider latency; 20 concurrent users / p95 <= 500 ms is initial local benchmark goal, not production SLO proof.
- Correlation ID is returned on API responses. Audit records metadata only, not prompts, credentials or raw key.
- Keep worker and HTTP process independent. Ambiguous upstream dispatch stays unknown and must not be automatically repeated. Inspect task state and usage separately.
- Monitor pending/failed/unknown tasks, worker leases, database backups, private artifact disk usage and webhook failures. External monitoring/alerting on staging remains to configure.
- Re-run benchmark only in dedicated local disposable PostgreSQL database named manusasync_benchmark. Do not benchmark live provider or production database.
