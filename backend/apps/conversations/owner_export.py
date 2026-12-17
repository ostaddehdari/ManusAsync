"""Bounded, session-only portable owner export with verified active file bytes."""
import hashlib
import json
import tempfile
import zipfile
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q
from django.http import FileResponse
from django.views.decorators.http import require_GET
from apps.accounts.services import accounts_for
from apps.artifacts.services import artifact_path, DEFAULT_MAX
from apps.core.models import Artifact, Conversation, Message, Project, Task, UsageEvent
from apps.identity.views import error
from apps.workspaces.access import accessible_workspaces

MAX_ROWS = 1000
MAX_MANIFEST = 10*1024*1024
MAX_FILES = 50
MAX_FILE_BYTES = 25*1024*1024

class ExportTooLarge(ValueError):
    pass

class ManifestBudget:
    def __init__(self):
        self.remaining=MAX_MANIFEST
    def bounded(self, query, *fields):
        rows=[]
        for row in query.order_by("pk").values(*fields)[:MAX_ROWS+1].iterator(chunk_size=1):
            self.remaining-=len(json.dumps(row,cls=DjangoJSONEncoder,ensure_ascii=False,separators=(",",":")).encode())+1
            if len(rows)>=MAX_ROWS or self.remaining<0:
                raise ExportTooLarge
            rows.append(row)
        return rows

@require_GET
def owner_export(request):
    user=request.user
    if request.headers.get("Authorization") or not user.is_authenticated or not user.is_active:
        return error("UNAUTHORIZED","خروجی داده‌ها فقط با نشست کاربر مجاز است",401)
    accounts=accounts_for(user)
    conv=Conversation.objects.filter(owner=user,account__in=accounts,workspace__in=accessible_workspaces(user))
    tasks=Task.objects.filter(conversation__in=conv,account__in=accounts,requester=user)
    artifacts=Artifact.objects.filter(Q(task__in=tasks)|Q(task__isnull=True,draft_requester=user,draft_conversation__in=conv)).exclude(status__in=("deleted","purged"))
    file_rows=artifacts.filter(status="active").filter(Q(task__conversation__state="active")|Q(draft_conversation__state="active"))
    archive=None
    try:
        bounded=ManifestBudget().bounded
        manifest={
            "schema_version":1,
            "profile":{"id":user.pk,"email":user.email,"display_name":user.display_name},
            "workspaces":bounded(accessible_workspaces(user),"id","name"),
            "accounts":bounded(accounts,"id","workspace_id","label","provider","state","created_at"),
            "projects":bounded(Project.objects.filter(owner=user,workspace__in=accessible_workspaces(user)),"id","workspace_id","title","created_at","archived_at"),
            "conversations":bounded(conv,"id","workspace_id","account_id","project_id","title","state","created_at","updated_at"),
            "messages":bounded(Message.objects.filter(conversation__in=conv),"id","conversation_id","role","content","ordinal","created_at"),
            "tasks":bounded(tasks,"id","conversation_id","account_id","state","prompt","output_types","model","error_code","created_at","finished_at"),
            "usage":bounded(UsageEvent.objects.filter(task__in=tasks),"id","task_id","metric","amount","source","occurred_at"),
            "artifacts":bounded(artifacts,"id","task_id","draft_conversation_id","filename","mime","bytes","sha256","origin","status","created_at"),
            "notes":["Current accessible own workspaces only; archived text included.",
                "No keys, credentials, internal provider references, deleted/purged artifacts, or non-active file bytes.",
                "Archived artifact metadata may be included, but not archived file bytes.",
                "Bounded best-effort export, not a database backup or consistent forensic snapshot."]
        }
        file_ids=list(file_rows.order_by("pk").values_list("pk",flat=True)[:MAX_FILES+1])
        if len(file_ids)>MAX_FILES:raise ExportTooLarge
        paths={str(i):"artifacts/"+str(i) for i in file_ids}
        for a in manifest["artifacts"]:
            a["archive_path"]=paths.get(str(a["id"]))
        raw=json.dumps(manifest,cls=DjangoJSONEncoder,ensure_ascii=False,separators=(",",":")).encode()
        if len(raw)>MAX_MANIFEST:raise ExportTooLarge
        archive=tempfile.SpooledTemporaryFile(max_size=2*1024*1024,mode="w+b")
        total=0
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_STORED) as bundle:
            bundle.writestr("manifest.json",raw)
            for pk in file_ids:
                a=file_rows.filter(pk=pk).first()
                if not a:raise ValueError("Export changed")
                with artifact_path(a).open("rb") as stream:
                    data=stream.read(DEFAULT_MAX+1)
                if len(data)!=a.bytes or len(data)>DEFAULT_MAX or hashlib.sha256(data).hexdigest()!=a.sha256:
                    raise ValueError("Artifact integrity")
                total+=len(data)
                if total>MAX_FILE_BYTES:raise ExportTooLarge
                bundle.writestr(paths[str(pk)],data)
        archive.seek(0)
        response=FileResponse(archive,as_attachment=True,filename="manusasync-owner-export.zip",content_type="application/zip")
        response["Cache-Control"]="no-store"
        response["X-Content-Type-Options"]="nosniff"
        return response
    except ExportTooLarge:
        if archive is not None:archive.close()
        return error("EXPORT_LIMIT","حجم خروجی بیش از حد مجاز است؛ از خروجی صفحه‌ای و دانلود فایل جداگانه استفاده کنید",413)
    except (OSError,ValueError):
        if archive is not None:archive.close()
        return error("EXPORT_UNAVAILABLE","خروجی کامل در دسترس نیست؛ وضعیت داده‌ها را بررسی کنید",409)
    except Exception:
        if archive is not None:archive.close()
        raise
