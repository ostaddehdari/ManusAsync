"""Synthetic isolated PostgreSQL benchmark; refuses non-local or non-benchmark DB."""
import os,sys,time,statistics,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
if os.environ.get("MANUS_TESTING")!="1" or os.environ.get("POSTGRES_HOST") not in ("127.0.0.1","localhost") or os.environ.get("POSTGRES_DB")!="manusasync_benchmark":
    raise SystemExit("Refusing non-isolated benchmark database")
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django
django.setup()
from django.test import Client
from django.db import close_old_connections
from apps.core.models import User,Workspace,Membership,ProviderAccount,Conversation,Task
from django.conf import settings
settings.ALLOWED_HOSTS=["testserver"]
users=[]
for i in range(20):
    u,_=User.objects.get_or_create(email=f"bench{i}@example.test")
    w,_=Workspace.objects.get_or_create(owner=u,name="Benchmark")
    Membership.objects.get_or_create(user=u,workspace=w)
    a,_=ProviderAccount.objects.get_or_create(workspace=w,label="Mock",defaults={"created_by":u,"provider":"mock","state":"active"})
    c,_=Conversation.objects.get_or_create(workspace=w,account=a,owner=u,title="Bench")
    Task.objects.get_or_create(account=a,conversation=c,requester=u,idempotency_key="bench",defaults={"prompt":"synthetic"})
    users.append(u)
barrier=Barrier(20)
def work(u):
    close_old_connections()
    client=Client()
    try:
        client.force_login(u)
        barrier.wait(timeout=30)
        times=[]
        for _ in range(5):
            start=time.perf_counter()
            r=client.get("/api/v1/dashboard/")
            times.append((time.perf_counter()-start)*1000)
            if r.status_code!=200 or r.json()["tasks"]!=1:raise RuntimeError("invalid result")
        return times
    finally:close_old_connections()
start=time.perf_counter()
with ThreadPoolExecutor(max_workers=20) as pool:times=sum(pool.map(work,users),[])
elapsed=time.perf_counter()-start
p95=sorted(times)[int(.95*len(times))-1]
print(json.dumps({"users":20,"requests":len(times),"p50_ms":round(statistics.median(times),2),"p95_ms":round(p95,2),"max_ms":round(max(times),2),"errors":0,"elapsed_seconds":round(elapsed,2),"target_p95_ms":500,"provider_calls":0}))
sys.exit(0 if p95<=500 else 1)
