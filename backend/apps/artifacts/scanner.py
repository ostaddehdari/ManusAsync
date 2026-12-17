"""Fail-closed quarantine scanning with an operator-managed clamd UNIX socket."""
import hashlib
import os
import socket
import struct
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
    verdict = scan_bytes(data, os.environ.get("MANUS_CLAMD_SOCKET"))
    if verdict == "clean":
        a.status = "active"
    elif verdict == "infected":
        a.status = "rejected"
    else:
        return verdict
    a.save(update_fields=["status"])
    return verdict
