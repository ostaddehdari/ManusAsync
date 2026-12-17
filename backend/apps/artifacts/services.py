import hashlib
import os
import uuid
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.core.models import Artifact,QuotaPolicy

ALLOWED={"text/plain","image/png","image/jpeg","audio/wav","audio/mpeg","application/pdf"}
DEFAULT_MAX=10*1024*1024

def storage_root():
    root=Path(os.environ.get("MANUS_ARTIFACT_ROOT",str(settings.BASE_DIR/"private-artifacts"))).resolve()
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    return root

def bytes_limit(task):
    q=QuotaPolicy.objects.filter(workspace=task.account.workspace).first()
    a=QuotaPolicy.objects.filter(account=task.account).first()
    k=QuotaPolicy.objects.filter(key=task.key).first() if task.key else None
    return min([DEFAULT_MAX]+[x.max_bytes for x in (q,a,k) if x])

def validate(mime,data,max_bytes):
    if mime not in ALLOWED or not isinstance(data,bytes) or len(data)>max_bytes:raise ValueError("Invalid file type or size")
    signatures={"image/png":b"\x89PNG\r\n\x1a\n","image/jpeg":b"\xff\xd8\xff","audio/wav":b"RIFF","application/pdf":b"%PDF-"}
    if mime in signatures and not data.startswith(signatures[mime]):raise ValueError("Invalid file signature")
    if mime=="text/plain":data.decode("utf-8")
    if mime=="audio/mpeg" and not (data.startswith(b"ID3") or (len(data)>2 and data[0]==255 and data[1]&224==224)):raise ValueError("Invalid audio")

def save_artifact(task,filename,mime,data,expected_sha=None,status="active",origin="output"):
    validate(mime,data,bytes_limit(task))
    clean=Path(filename).name.replace("\\","_")[:255]
    if not clean or clean in (".",".."):raise ValueError("Invalid filename")
    digest=hashlib.sha256(data).hexdigest()
    if expected_sha and digest!=expected_sha:raise ValueError("Checksum mismatch")
    key=uuid.uuid4().hex;path=storage_root()/key
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb") as f:f.write(data)
        return Artifact.objects.create(task=task,filename=clean,mime=mime,bytes=len(data),sha256=digest,storage_key=key,status=status,origin=origin)
    except Exception:
        path.unlink(missing_ok=True)
        raise

def artifact_path(a):
    if len(a.storage_key)!=32 or any(c not in "0123456789abcdef" for c in a.storage_key):raise ValueError("Invalid storage ref")
    return storage_root()/a.storage_key

def delete_artifact(a):
    Artifact.objects.filter(pk=a.pk).update(status="deleted",deleted_at=timezone.now())
