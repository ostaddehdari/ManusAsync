"""Disposable-only HTTPS acceptance of the mock provider through the actual gateway.

Never accepts a remote URL, user account, upstream credential, insecure TLS, redirect or proxy.
Credentials and state are generated in protected CI-local files, never printed.
"""
import argparse
import hashlib
import http.cookiejar
import io
import json
from pathlib import Path
import re
import secrets
import ssl
import time
import urllib.error
import urllib.request
import zipfile

ORIGIN = "https://localhost:18443"
BASE = ORIGIN + "/ManusAsync/api/"
CLEAN = b"ordinary inert fixture"
FLAGGED = b"MANUSASYNC_INERT_TEST_MARKER_2026"

class AcceptanceError(Exception):
    pass

def require(condition, label):
    if not condition:
        raise AcceptanceError(label)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class Client:
    def __init__(self, cafile):
        self.jar=http.cookiejar.CookieJar()
        self.opener=urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=cafile)),
            urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf=None

    def call(self, path, status=200, method="GET", data=None, headers=None, label="request"):
        # Every path is constructed from the fixed API prefix and application-generated IDs.
        require(not path.startswith("/") and "://" not in path and ".." not in path, "invalid scoped request")
        h={"Accept":"application/json","Origin":ORIGIN}
        if method=="POST" and self.csrf:h["X-CSRFToken"]=self.csrf
        if isinstance(data,dict):
            data=json.dumps(data).encode();h["Content-Type"]="application/json"
        h.update(headers or {})
        req=urllib.request.Request(BASE+path,data=data,headers=h,method=method)
        try:
            res=self.opener.open(req,timeout=15)
        except urllib.error.HTTPError as failure:
            res=failure
        with res:
            raw=res.read(36*1024*1024+1)
            require(len(raw)<=36*1024*1024,"response limit")
            require(res.status==status,label+" unexpected HTTP status "+str(res.status))
            return raw,res.headers

    def json(self,path,status=200,method="GET",data=None,headers=None,label="JSON"):
        raw,h=self.call(path,status,method,data,headers,label)
        require(h.get_content_type()=="application/json",label+" content type")
        return json.loads(raw)

    def login(self, user):
        self.json("v1/auth/login/",403,"POST",user,label="missing CSRF denied")
        self.csrf=self.json("v1/auth/csrf/",label="CSRF")["csrfToken"]
        res=self.json("v1/auth/login/",200,"POST",user,label="login")
        self.csrf=res["csrfToken"]
        require(res["user"]["email"]==user["email"],"identity mismatch")
        cookies={c.name:c for c in self.jar}
        require(cookies["sessionid"].secure and cookies["csrftoken"].secure,"Secure cookies missing")
        require(any(k.lower()=="httponly" for k in cookies["sessionid"]._rest),"HttpOnly missing")
        require(self.json("v1/me/")["user"]["email"]==user["email"],"session identity")
        return self

    def logout(self):
        self.json("v1/auth/logout/",200,"POST",{},label="logout")
        self.json("v1/me/",401,label="logout denial")

def upload(client,cid,data,name):
    boundary="ManusFixture"+secrets.token_hex(16)
    body=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"conversation_id\"\r\n\r\n{cid}\r\n"
          f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
          "Content-Type: text/plain\r\n\r\n").encode()+data+f"\r\n--{boundary}--\r\n".encode()
    r=client.json("v1/uploads/",201,"POST",body,{"Content-Type":"multipart/form-data; boundary="+boundary},label="upload")
    require(r["status"]=="quarantined","upload was not quarantined")
    client.call("v1/artifacts/"+r["id"]+"/download/",404,label="quarantine denied")
    return r["id"]

def wait_task(client,tid):
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        task=client.json("v1/tasks/"+tid+"/",label="task status")
        if task["status"]=="succeeded":return task
        require(task["status"] in ("queued","running"),"mock task did not succeed")
        time.sleep(1)
    raise AcceptanceError("worker did not complete within 60 seconds")

def download(client,artifact):
    raw,h=client.call("v1/artifacts/"+artifact["id"]+"/download/",label="download")
    require(len(raw)==artifact["bytes"] and hashlib.sha256(raw).hexdigest()==artifact["sha256"],"download integrity")
    require(h["Cache-Control"]=="no-store" and h["X-Content-Type-Options"]=="nosniff","private file headers")
    return raw

def prepare(a,b):
    w=a.json("v1/me/")["workspaces"]
    require(len(w)==1,"isolated owner workspace")
    b.call("v1/workspaces/"+w[0]["id"]+"/",404,label="workspace isolation")
    live=a.json("v1/accounts/",201,"POST",{"workspace_id":w[0]["id"],"label":"Disabled live fixture","provider":"manus"},label="live account metadata")
    a.json("v1/accounts/"+live["id"]+"/check/",409,"POST",{},label="live gate denied")
    acc=a.json("v1/accounts/",201,"POST",{"workspace_id":w[0]["id"],"label":"Mock fixture","provider":"mock"},label="mock account")
    a.json("v1/accounts/"+acc["id"]+"/connect/",202,"POST",{},label="mock connect")
    body={"account_id":acc["id"],"prompt":"isolated authenticated fixture","output_types":["text","audio","image","file"]}
    h={"Idempotency-Key":"ci-auth-fixture"}
    t=a.json("v1/tasks/",202,"POST",body,h,label="task submit")
    require(a.json("v1/tasks/",202,"POST",body,h,label="deduplicate")["id"]==t["id"],"idempotency mismatch")
    task=wait_task(a,t["id"])
    ev,h=a.call("v1/tasks/"+t["id"]+"/events/",label="events")
    require(h.get_content_type()=="text/event-stream" and b"event: delta" in ev and b"id: " in ev,"SSE events")
    seq=int(re.findall(rb"id: (\d+)",ev)[-1])
    tail,_=a.call("v1/tasks/"+t["id"]+"/events/?cursor="+str(seq),label="SSE resume")
    require(b"id: " not in tail,"SSE cursor replay")
    ar=a.json("v1/tasks/"+t["id"]+"/artifacts/")["results"]
    require({v["mime"] for v in ar}=={"audio/wav","image/png","text/plain"},"synthetic media")
    for art in ar:
        download(a,art)
        b.call("v1/artifacts/"+art["id"]+"/download/",404,label="cross-tenant download")
        if art["mime"] in ("audio/wav","image/png"):
            a.call("v1/artifacts/"+art["id"]+"/preview/",label="passive preview")
    b.call("v1/tasks/"+t["id"]+"/",404,label="cross-tenant task")
    clean=upload(a,task["conversation_id"],CLEAN,"clean.txt")
    flagged=upload(a,task["conversation_id"],FLAGGED,"flagged.txt")
    print("PASS: HTTPS trust, Secure/HttpOnly session, CSRF, tenant isolation, live gate denial, worker, idempotency, SSE and three synthetic media downloads")
    return {"task":t["id"],"conversation":task["conversation_id"],"files":ar,"clean":clean,"flagged":flagged}

def statuses(a,state,clean,flagged):
    for key,wanted in (("clean",clean),("flagged",flagged)):
        r=a.json("v1/uploads/"+state[key]+"/",label="quarantine status")
        require(r["status"]==wanted,"unexpected scanner verdict")

def finish(a,b,state):
    statuses(a,state,"active","rejected")
    raw,_=a.call("v1/artifacts/"+state["clean"]+"/download/",label="released input")
    require(raw==CLEAN,"released input integrity")
    a.call("v1/artifacts/"+state["flagged"]+"/download/",404,label="flagged input denied")
    t=a.json("v1/tasks/"+state["task"]+"/messages/",202,"POST",{"prompt":"synthetic attachment follow-up","attachment_ids":[state["clean"]],"output_types":["text"]},{"Idempotency-Key":"ci-auth-followup"},label="follow-up")
    done=wait_task(a,t["id"])
    require(any(e["kind"]=="attachments" for e in done["events"]),"attachment dispatch evidence")
    archive,h=a.call("v1/me/export/",label="owner ZIP")
    require(h.get_content_type()=="application/zip","ZIP content type")
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        manifest=json.loads(bundle.read("manifest.json"))
        tasks={v["id"] for v in manifest["tasks"]}
        require({state["task"],t["id"]}<=tasks,"ZIP task preservation")
        for art in manifest["artifacts"]:
            if art["archive_path"]:
                data=bundle.read(art["archive_path"])
                require(hashlib.sha256(data).hexdigest()==art["sha256"],"ZIP integrity")
    b.call("v1/artifacts/"+state["clean"]+"/download/",404,label="cross-tenant released input")
    print("PASS: real CLI clean/flagged verdicts, attachment follow-up, owner ZIP checksums, tenant isolation")
    return {**state,"followup":t["id"]}

def verify(a,b,state):
    require(a.json("v1/tasks/"+state["task"]+"/")["status"]=="succeeded","task lost after restart")
    for art in state["files"]:download(a,art)
    b.call("v1/tasks/"+state["task"]+"/",404,label="post-rollback tenant isolation")
    print("PASS: authenticated task/files and tenant isolation preserved through version transition")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["prepare","unavailable","finish","verify"])
    p.add_argument("--disposable",action="store_true",required=True)
    p.add_argument("--ca",required=True)
    p.add_argument("--credentials",required=True)
    p.add_argument("--state",required=True)
    args=p.parse_args()
    try:
        cred=Path(args.credentials);state_path=Path(args.state)
        require(cred.stat().st_mode&0o077==0,"fixture credentials must be private")
        users=json.loads(cred.read_text())
        require(len(users)==2 and all(re.fullmatch(r"ci-auth-[ab]@example\.test",u["email"]) for u in users),"disposable accounts required")
        a,b=[Client(args.ca).login(u) for u in users]
        if args.phase=="prepare":
            result=prepare(a,b);state_path.write_text(json.dumps(result))
        else:
            state=json.loads(state_path.read_text())
            if args.phase=="unavailable":
                statuses(a,state,"quarantined","quarantined")
                print("PASS: unavailable scanner kept both files quarantined")
            elif args.phase=="finish":state_path.write_text(json.dumps(finish(a,b,state)))
            else:verify(a,b,state)
        a.logout();b.logout()
    except AcceptanceError as exc:
        print("FAIL: "+str(exc));return 1
    except Exception:
        print("FAIL: fixture request, certificate or state was invalid; no private details printed");return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
