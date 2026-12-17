"""Fail-closed scan: explicit operator-selected local daemon or ClamAV CLI."""
import hashlib
import os
import socket
import struct
import subprocess
from django.db import transaction
from apps.core.models import Artifact
from apps.artifacts.services import artifact_path, DEFAULT_MAX, validate

def scan_bytes(data, socket_path):
    if not socket_path:
        return "unavailable"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(5)
            conn.connect(socket_path)
            conn.sendall(b"zINSTREAM\0")
            for offset in range(0, len(data), 65536):
                chunk = data[offset:offset+65536]
                conn.sendall(struct.pack("!I", len(chunk)) + chunk)
            conn.sendall(b"\0"*4)
            result = bytearray()
            while len(result) < 4096 and b"\0" not in result:
                chunk = conn.recv(4096-len(result))
                if not chunk:
                    break
                result.extend(chunk)
            if result == b"stream: OK\0":
                return "clean"
            if result.startswith(b"stream: ") and result.endswith(b" FOUND\0"):
                return "infected"
    except OSError:
        pass
    return "unavailable"

def scan_cli(data, executable, database=None):
    # Operator configuration only. Never run through a shell or expose file bytes/logs.
    if not executable or not os.path.isabs(executable) or (database and not os.path.isabs(database)):
        return "unavailable"
    cmd=[executable,"--no-summary","--stdout"]
    if database:cmd.append("--database="+database)
    cmd.append("-")
    try:
        result=subprocess.run(cmd,input=data,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              timeout=30,check=False)
    except (OSError,subprocess.SubprocessError):
        return "unavailable"
    return {0:"clean",1:"infected"}.get(result.returncode,"unavailable")

def configured_scan(data):
    socket_path=os.environ.get("MANUS_CLAMD_SOCKET")
    executable=os.environ.get("MANUS_CLAMSCAN_PATH")
    # Ambiguous configuration must not silently fall through to a weaker scanner.
    if socket_path and executable:return "unavailable"
    if executable:return scan_cli(data,executable,os.environ.get("MANUS_CLAMSCAN_DATABASE"))
    return scan_bytes(data,socket_path)

@transaction.atomic
def scan_quarantined(artifact_id):
    a = Artifact.objects.select_for_update().filter(pk=artifact_id,status="quarantined").first()
    if a is None:
        return "skipped"
    try:
        with artifact_path(a).open("rb") as stream:
            data = stream.read(DEFAULT_MAX+1)
        validate(a.mime,data,DEFAULT_MAX)
        if len(data)!=a.bytes or hashlib.sha256(data).hexdigest()!=a.sha256:
            return "invalid"
    except (OSError, ValueError):
        return "invalid"
    verdict = configured_scan(data)
    if verdict == "clean":
        a.status = "active"
    elif verdict == "infected":
        a.status = "rejected"
    else:
        return verdict
    a.save(update_fields=["status"])
    return verdict
