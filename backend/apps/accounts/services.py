import os
from cryptography.fernet import Fernet
from django.http import Http404
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from apps.core.models import ProviderAccount, CredentialRef, AuditLog, ApiKey
from apps.workspaces.access import accessible_workspaces

def accounts_for(user):
    return ProviderAccount.objects.filter(workspace__in=accessible_workspaces(user),created_by=user)

def account_for(user, account_id):
    try:return accounts_for(user).get(pk=account_id)
    except (ProviderAccount.DoesNotExist,ValidationError):raise Http404

def cipher():
    key=os.environ.get("MANUS_CREDENTIAL_ENCRYPTION_KEY")
    if not key:
        raise ValueError("Credential encryption unavailable")
    return Fernet(key.encode())

@transaction.atomic
def store_credential(account, secret):
    if not isinstance(secret,str) or not secret.strip() or len(secret)>4096 or any(c in secret for c in "\r\n"):
        raise ValueError("Invalid credential")
    account=ProviderAccount.objects.select_for_update().get(pk=account.pk)
    if account.state=="revoked":
        raise ValueError("Revoked account")
    encrypted=cipher().encrypt(secret.encode())
    version=(CredentialRef.objects.filter(account=account).aggregate(n=Max("key_version"))["n"] or 0)+1
    CredentialRef.objects.filter(account=account,status="active").update(status="revoked",encrypted_secret=b"",rotated_at=timezone.now())
    CredentialRef.objects.create(account=account,encrypted_secret=encrypted,key_version=version)
    account.state="pending";account.capability={};account.save(update_fields=["state","capability"])
    return account

@transaction.atomic
def revoke(account, actor):
    account=ProviderAccount.objects.select_for_update().get(pk=account.pk)
    account.state="revoked";account.revoked_at=timezone.now();account.capability={}
    account.save(update_fields=["state","revoked_at","capability"])
    CredentialRef.objects.filter(account=account).update(status="revoked",encrypted_secret=b"")
    ApiKey.objects.filter(account=account).update(status="revoked")
    AuditLog.objects.create(workspace=account.workspace,actor=actor,action="account.revoke",target_type="account",target_id=account.pk,result="success")
