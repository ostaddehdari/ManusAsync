# Quarantine operations
Uploads are private and linked to the authorized task. They remain quarantined by default.
Configure an operator-managed, local UNIX-domain clamd socket through MANUS_CLAMD_SOCKET
and grant only the application identity permission to connect. Run
`python manage.py scan_artifacts --limit 20` periodically with the same private
artifact storage as the app. A valid, explicit clamd INSTREAM clean reply releases
the file; infected files remain rejected, errors and checksum changes remain quarantined.
No cloud upload, implicit scanner bypass or raw scanner responses are logged.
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
The first message without an existing task does not support attachments yet.

Run scan_artifacts periodically using the deployment's authorized scheduler,
and purge_artifacts --days 90 in dry-run mode for reporting. Only an approved
retention policy should enable physical purge. Neither automatic purge nor
scanner socket configuration is enabled by default.
