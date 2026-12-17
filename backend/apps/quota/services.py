from django.utils import timezone
from apps.core.models import QuotaPolicy,Task

class QuotaExceeded(ValueError):pass

def enforce(account,key=None):
    """Caller holds workspace and account row locks. Count reservations as usage."""
    now=timezone.now();day=now.replace(hour=0,minute=0,second=0,microsecond=0);month=day.replace(day=1)
    targets=[({"workspace":account.workspace},{"account__workspace":account.workspace}),
             ({"account":account},{"account":account})]
    if key:targets.append(({"key":key},{"key":key}))
    for policy_filter,task_filter in targets:
        policy=QuotaPolicy.objects.filter(**policy_filter).first()
        daily,monthly,concurrency=(policy.daily_limit,policy.monthly_limit,policy.concurrency) if policy else (100,1000,2)
        q=Task.objects.filter(**task_filter)
        if q.filter(created_at__gte=day).count()>=daily:raise QuotaExceeded("DAILY_LIMIT")
        if q.filter(created_at__gte=month).count()>=monthly:raise QuotaExceeded("MONTHLY_LIMIT")
        if q.filter(state__in=["queued","running","needs_input","cancel_requested"]).count()>=concurrency:raise QuotaExceeded("CONCURRENCY_LIMIT")
