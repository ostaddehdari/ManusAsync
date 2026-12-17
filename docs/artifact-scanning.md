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
