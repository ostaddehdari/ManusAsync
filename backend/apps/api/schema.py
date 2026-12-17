from django.http import JsonResponse,HttpResponse
from django.views.decorators.http import require_GET
from django.utils.html import format_html
from apps.identity.views import error

def build_schema():
    paths={}
    session=[{"Session":[]}]
    both=[{"Session":[]},{"Bearer":[]}]
    def obj(required, **properties):
        return {"type":"object","properties":properties,**({"required":required} if required else {})}
    string={"type":"string"}
    uuid={"type":"string","format":"uuid"}
    password={"type":"string","format":"password","maxLength":1024,"writeOnly":True}
    integer={"type":"integer","minimum":0,"maximum":10**9}
    error_response={"description":"Request failed","content":{"application/json":{"schema":{"$ref":"#/components/schemas/ErrorEnvelope"}}}}
    taskbody={"type":"object","required":["prompt"],"properties":{"account_id":{"type":"string","format":"uuid"},"conversation_id":{"type":"string","format":"uuid"},"prompt":{"type":"string","maxLength":20000},"output_types":{"type":"array","items":{"type":"string","enum":["text","audio","image","file"]}},"model":{"type":"string"},"attachment_ids":{"type":"array","maxItems":5,"uniqueItems":True,"items":{"type":"string","format":"uuid"}}}}
    def add(path,method,summary,security=None,body=None,success="200",idempotent=False):
        params=[{"name":part.split("}")[0],"in":"path","required":True,"schema":{"type":"string","format":"uuid"}} for part in path.split("{")[1:]]
        if idempotent:params.append({"name":"Idempotency-Key","in":"header","required":True,"schema":{"type":"string","maxLength":100}})
        op={"summary":summary,"operationId":method+"_"+path.replace("/","_").replace("{","").replace("}",""),"security":security if security is not None else session,"responses":{success:{"description":"Success"},"401":{"description":"Authentication required"},"403":{"description":"Forbidden"},"404":{"description":"Not found"},"422":{"description":"Invalid request"},"429":{"description":"Quota exceeded"}}}
        for code in ("400","401","403","404","405","409","413","422","429","500","503"):
            op["responses"][code]=error_response
        if params:op["parameters"]=params
        if body:op["requestBody"]={"required":True,"content":{"application/json":{"schema":body}}}
        paths.setdefault(path,{})[method]=op
    add("/auth/csrf/","get","CSRF token",[])
    add("/auth/login/","post","Session login",[],{"type":"object","required":["email","password"],"properties":{"email":{"type":"string","format":"email"},"password":{"type":"string","format":"password"}}})
    add("/auth/logout/","post","Session logout")
    add("/auth/password/change/","post","Change current password",body=obj(["old_password","new_password"],old_password=password,new_password=password))
    add("/auth/password/reset/","post","Request generic password reset",[],obj(["email"],email={"type":"string","format":"email"}))
    add("/auth/password/reset/confirm/","post","Confirm single-use reset",[],obj(["uid","token","password"],uid=string,token={"type":"string","writeOnly":True},password=password))
    add("/me/","get","User profile")
    add("/me/export/","get","Bounded owner data ZIP, session only")
    paths["/me/export/"]["get"]["responses"]["200"]={"description":"Owner export ZIP","content":{"application/zip":{"schema":{"type":"string","format":"binary"}}}}
    add("/workspaces/","get","List workspaces")
    add("/workspaces/{workspace_id}/","get","Workspace membership")
    add("/accounts/","get","List accounts")
    add("/accounts/","post","Create account",body={"type":"object","required":["workspace_id","label","provider"],"properties":{"workspace_id":{"type":"string","format":"uuid"},"label":{"type":"string"},"provider":{"type":"string","enum":["manus","mock"]}}},success="201")
    add("/accounts/{account_id}/connect/","post","Connect account (mock: empty body; real: protected API key)",body=obj([],api_key={"type":"string","writeOnly":True}),success="202")
    paths["/accounts/{account_id}/connect/"]["post"]["requestBody"]["required"]=False
    for op in ("check","disconnect"):add("/accounts/{account_id}/"+op+"/","post",op+" account")
    add("/accounts/{account_id}/keys/","get","List local API keys")
    add("/accounts/{account_id}/keys/","post","Issue key once",body={"type":"object","required":["name","scopes"],"properties":{"name":{"type":"string"},"scopes":{"type":"array","items":{"type":"string"}},"expires_at":{"type":"string","format":"date-time"}}},success="201")
    add("/keys/{key_id}/revoke/","post","Revoke one key")
    add("/projects/","get","List projects")
    add("/projects/","post","Create project",body=obj(["workspace_id","title"],workspace_id=uuid,title={"type":"string","maxLength":200}),success="201")
    add("/conversations/","get","List conversations")
    add("/conversations/","post","Create conversation",body={"type":"object","required":["account_id"],"properties":{"account_id":{"type":"string","format":"uuid"},"title":{"type":"string"},"project_id":uuid}},success="201")
    paths["/conversations/"]["get"]["parameters"]=[{"name":"account_id","in":"query","schema":uuid},{"name":"project_id","in":"query","schema":uuid},{"name":"q","in":"query","schema":{"type":"string","maxLength":200}}]
    add("/conversations/{conversation_id}/","get","Conversation history")
    paths["/conversations/{conversation_id}/"]["get"]["parameters"].append({"name":"after","in":"query","schema":{"type":"integer","minimum":0}})
    add("/conversations/{conversation_id}/export/","get","Export one page of owner history as JSON")
    paths["/conversations/{conversation_id}/export/"]["get"]["parameters"].append({"name":"after","in":"query","schema":{"type":"integer","minimum":0}})
    add("/conversations/{conversation_id}/archive/","post","Archive conversation without physical deletion")
    add("/tasks/","get","List tasks",both)
    add("/tasks/","post","Queue task",both,taskbody,"202",True)
    add("/tasks/{task_id}/","get","Task status",both)
    add("/tasks/{task_id}/messages/","post","Follow-up (mock available)",both,taskbody,"202",True)
    add("/tasks/{task_id}/events/","get","SSE cursor replay",both)
    sse=paths["/tasks/{task_id}/events/"]["get"]
    sse["parameters"] += [{"name":"cursor","in":"query","schema":{"type":"integer","minimum":0}},{"name":"Last-Event-ID","in":"header","schema":{"type":"integer","minimum":0}}]
    sse["responses"]["200"]={"description":"Bounded event stream; reconnect at latest ID","content":{"text/event-stream":{"schema":string}}}
    add("/tasks/{task_id}/cancel/","post","Cancel queued task",both,success="202")
    add("/tasks/{task_id}/artifacts/","get","List private artifacts",both)
    add("/artifacts/{artifact_id}/download/","get","Download authorized file",both)
    paths["/artifacts/{artifact_id}/download/"]["get"]["responses"]["200"]={"description":"Private file","content":{"application/octet-stream":{"schema":{"type":"string","format":"binary"}}}}
    add("/artifacts/{artifact_id}/preview/","get","Private passive image/audio output preview",both)
    paths["/artifacts/{artifact_id}/preview/"]["get"]["responses"]["200"]={"description":"Passive media only","content":{mime:{"schema":{"type":"string","format":"binary"}} for mime in ("image/png","image/jpeg","audio/wav","audio/mpeg")}}
    add("/artifacts/{artifact_id}/delete/","post","Logically delete artifact",both)
    add("/uploads/","get","List conversation draft inputs",both)
    paths["/uploads/"]["get"]["parameters"]=[{"name":"conversation_id","in":"query","required":True,"schema":{"type":"string","format":"uuid"}}]
    add("/uploads/","post","Quarantine file",both,success="201")
    add("/uploads/{artifact_id}/","get","Check input scan status",both)
    paths["/uploads/"]["post"]["requestBody"]={"required":True,"content":{"multipart/form-data":{"schema":{"type":"object","required":["file"],"oneOf":[{"required":["task_id"]},{"required":["conversation_id"]}],"properties":{"task_id":{"type":"string","format":"uuid"},"conversation_id":{"type":"string","format":"uuid"},"file":{"type":"string","format":"binary"}}}}}}
    add("/dashboard/","get","User dashboard")
    add("/admin/users/","get","Admin user list")
    add("/admin/users/","post","Admin create user",body=obj(["email","password"],email={"type":"string","format":"email"},password=password,display_name=string),success="201")
    add("/admin/users/{user_id}/","patch","Suspend or activate user",body=obj(["is_active"],is_active={"type":"boolean"}))
    add("/admin/overview/","get","Admin overview")
    add("/admin/audit/","get","Sanitized audit (JSON or CSV)")
    paths["/admin/audit/"]["get"]["parameters"]=[{"name":"format","in":"query","schema":{"type":"string","enum":["csv"]}}]
    add("/admin/keys/","get","Admin redacted key metadata")
    add("/admin/keys/{key_id}/revoke/","post","Admin revoke local API key")
    add("/admin/quotas/","get","Quota settings")
    add("/admin/quotas/","post","Update quota",body=obj(["workspace_id","daily_limit","monthly_limit","concurrency","max_bytes"],workspace_id=uuid,daily_limit=integer,monthly_limit=integer,concurrency=integer,max_bytes=integer))
    add("/webhooks/","get","List webhook subscriptions")
    add("/webhooks/","post","Create opted-in webhook",body=obj(["workspace_id","url","secret_ref","events"],workspace_id=uuid,url={"type":"string","format":"uri"},secret_ref=string,events={"type":"array","items":{"type":"string","enum":["done","status","error"]}},enabled={"type":"boolean"}),success="201")
    return {"openapi":"3.0.3","info":{"title":"ManusAsync API","version":"0.1.0","description":"Authorized asynchronous tasks. Mock outputs are synthetic; real capabilities require live acceptance."},"servers":[{"url":"/ManusAsync/api/v1"}],"paths":paths,"components":{"schemas":{"ErrorEnvelope":obj(["error"],error=obj(["code","message","correlation_id"],code=string,message=string,correlation_id=string))},"securitySchemes":{"Session":{"type":"apiKey","in":"cookie","name":"sessionid"},"Bearer":{"type":"http","scheme":"bearer"}}}}

@require_GET
def schema(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    return JsonResponse(build_schema())

@require_GET
def docs(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    return HttpResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>ManusAsync API</title><link rel="stylesheet" href="/ManusAsync/swagger-ui/swagger-ui.css"></head><body><div id="swagger-ui"></div><script src="/ManusAsync/swagger-ui/swagger-ui-bundle.js"></script><script src="/ManusAsync/swagger-ui/init.js"></script></body></html>""")
