# Release and rollback gate
Release is blocked until S01-W02-T01 live connection is accepted, media/retention/scanning acceptance and desktop/mobile browser checks are recorded, staging HTTPS and restoration are verified, and a specific release decision is approved. Never treat a code commit as deployment. No live calls, purchases or public cutover from this candidate.

Release checklist: pin tested source commit and image digests; confirm isolated staging smoke; backup database and artifact volume securely and test restore; verify DNS/TLS route non-disruption with owner; enable real provider only with authorized account and explicit environment gate; audit and verify API scope; observe error rates and worker state; record actual smoke and version. Rollback: stop traffic to changed application only, switch known-good tested image or checkout, preserve current DB and artifacts. If migration is incompatible, coordinate verified restored snapshot before cutover. Never use compose down -v, delete data, or system prune as a rollback.

Synthetic staging mode is not real-provider acceptance. A rehearsal on an
ephemeral CI runner can demonstrate Docker build and local subpath smoke, but
does not prove the designated remote host, public TLS or non-disruption gate.

Migration 0003 is additive: the artifact origin column has a database-level
default for previous code, and the new attachment link table is separate.
Before any rollback, stop accepting jobs and drain or explicitly cancel
queued attachment-dependent tasks; previous code cannot interpret the
new links. Preserve the database and file volume. The CI rehearsal uses
the previous pinned images with migration 0003 retained, not a destructive
migration reversal.

Migration 0004 adds nullable draft input scope fields and a check constraint. Old successful task-linked writes remain valid. Drain attachment-dependent jobs before rollback; older builds cannot use unbound conversation drafts. Do not reverse migrations automatically while such drafts exist. CI reuses the synthetic DB and volumes and tests the old image against the new schema.

The actual CI rollback rehearsal passed on pinned prior/candidate Docker images with migration 0004 retained; source archive readability was corrected without changing private env permissions. For target execution use the protected step-by-step checklist in final-acceptance-fa.md; do not apply the rehearsal to real server data.
