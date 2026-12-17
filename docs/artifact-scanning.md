# Quarantine operations
Uploads are private and linked to the authorized task. They remain quarantined by default.
Configure an operator-managed, local UNIX-domain clamd socket through MANUS_CLAMD_SOCKET
and grant only the application identity permission to connect. Run
`python manage.py scan_artifacts --limit 20` periodically with the same private
artifact storage as the app. A valid, explicit clamd INSTREAM clean reply releases
the file; infected files remain rejected, errors and checksum changes remain quarantined.
No cloud upload, implicit scanner bypass or raw scanner responses are logged.
Alternatively set an absolute MANUS_CLAMSCAN_PATH (e.g. /usr/bin/clamscan) and optionally an absolute MANUS_CLAMSCAN_DATABASE. This invokes the locally installed ClamAV engine with bounded stdin and time, not a shell. Exit code 0 releases, 1 rejects, all other outcomes remain quarantined. Set only one scanner backend; both configured is fail-closed.
The scanner is not bundled or enabled by default; test the installed signature
database, clean and standard anti-malware test fixtures before scheduling.
A task owner can logically delete quarantined/rejected uploads; physical deletion
of logically deleted artifacts is separately controlled by the existing
`purge_artifacts --days 90` dry-run command and explicit `--apply`.
No automatic physical deletion is enabled. Upload forwarding to an upstream task
and live media/follow-up are not supported until separately verified.

## Offline follow-up attachments
New uploads have origin=input; older artifacts default to output rather than
being silently accepted as scanned input. Upload a file against an existing
authorized task, use GET /api/v1/uploads/{artifact_id}/ to observe the scan
status, and include active input IDs as attachment_ids when queuing a follow-up
in the same conversation. Up to five files and the task byte quota (maximum
10 MiB total) are allowed. Bearer access requires tasks:write, files:write,
artifacts:read and the exact originating key. Files are re-read and verified
before dispatch; a deleted, modified or inaccessible file blocks execution.
The mock receives actual bytes but emits only a count and synthetic outputs.
Live Manus rejects attachments before network access. The React form supports
upload, manual scan status refresh and follow-up from a completed task.
For the first message, create a conversation first and POST multipart with
conversation_id instead of task_id. GET /uploads/?conversation_id=... lists
its draft inputs; the app restores these on conversation selection. Drafts
are scoped to the requester, conversation and originating API key, limited
to 5 files and aggregate byte quota, and bound atomically to the queued task
only after scanning. An old task_id upload remains backward compatible.
Deleting an unbound input is logical deletion; physical purge remains separate.

Run scan_artifacts periodically using the deployment's authorized scheduler,
and purge_artifacts --days 90 in dry-run mode for reporting. Only an approved
retention policy should enable physical purge. Neither automatic purge nor
scanner socket configuration is enabled by default.

Optional scheduling: run `python manage.py runartifactmaintenance --interval 60 --limit 20 --days 90` as a separate supervised process with the same environment and artifact volume. It scans in bounded batches and reports retention eligibility only (no automatic physical purge). `--once` is a one-pass operational check. Configure and verify a real maintained signature database on the deployment host. CI uses an inert custom signature only to prove scanner integration, not real-world detection coverage.

Private preview is available only for active output PNG/JPEG and WAV/MP3, through the same owner/key authorization as downloads; inputs and PDF/text are not rendered inline. No-store, nosniff and restrictive response CSP are applied. UI logical deletion cuts subsequent preview/download access; the physical file is preserved until approved retention. For larger media, seek/range delivery and upstream acceptance remain separate from this synthetic preview.
