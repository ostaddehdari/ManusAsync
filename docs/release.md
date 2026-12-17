# Release and rollback gate
Release is blocked until S01-W02-T01 live connection is accepted, media/retention/scanning acceptance and desktop/mobile browser checks are recorded, staging HTTPS and restoration are verified, and a specific release decision is approved. Never treat a code commit as deployment. No live calls, purchases or public cutover from this candidate.

Release checklist: pin tested source commit and image digests; confirm isolated staging smoke; backup database and artifact volume securely and test restore; verify DNS/TLS route non-disruption with owner; enable real provider only with authorized account and explicit environment gate; audit and verify API scope; observe error rates and worker state; record actual smoke and version. Rollback: stop traffic to changed application only, switch known-good tested image or checkout, preserve current DB and artifacts. If migration is incompatible, coordinate verified restored snapshot before cutover. Never use compose down -v, delete data, or system prune as a rollback.

Synthetic staging mode is not real-provider acceptance. A rehearsal on an
ephemeral CI runner can demonstrate Docker build and local subpath smoke, but
does not prove the designated remote host, public TLS or non-disruption gate.
