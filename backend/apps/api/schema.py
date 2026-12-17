from django.http import JsonResponse,HttpResponse
from django.views.decorators.http import require_GET
from django.utils.html import format_html
from apps.identity.views import error

def build_schema():
    paths={}
    session=[{"Session":[]}]
    both=[{"Session":[]},{"Bearer":[]}]
    taskbody={"type":"object","required":["prompt"],"properties":{"account_id":{"type":"string","format":"uuid"},"conversation_id":{"type":"string","format":"uuid"},"prompt":{"type":"string","maxLength":20000},"output_types":{"type":"array","items":{"type":"string","enum":["text","audio","image","file"]}},"model":{"type":"string"},"attachment_ids":{"type":"array","maxItems":5,"uniqueItems":True,"items":{"type":"string","format":"uuid"}}}}
    def add(path,method,summary,security=None,body=None,success="200",idempotent=False):
        params=[{"name":part.split("}")[0],"in":"path","required":True,"schema":{"type":"string","format":"uuid"}} for part in path.split("{")[1:]]
        if idempotent:params.append({"name":"Idempotency-Key","in":"header","required":True,"schema":{"type":"string","maxLength":100}})
        op={"summary":summary,"operationId":method+"_"+path.replace("/","_").replace("{","").replace("}",""),"security":security if security is not None else session,"responses":{success:{"description":"Success"},"401":{"description":"Authentication required"},"403":{"description":"Forbidden"},"404":{"description":"Not found"},"422":{"description":"Invalid request"},"429":{"description":"Quota exceeded"}}}
        if params:op["parameters"]=params
        if body:op["requestBody"]={"required":True,"content":{"application/json":{"schema":body}}}
        paths.setdefault(path,{})[method]=op
    add("/auth/csrf/","get","CSRF token",[])
    add("/auth/login/","post","Session login",[],{"type":"object","required":["email","password"],"properties":{"email":{"type":"string","format":"email"},"password":{"type":"string","format":"password"}}})
    add("/auth/logout/","post","Session logout")
    add("/me/","get","User profile")
    add("/workspaces/","get","List workspaces")
    add("/accounts/","get","List accounts")
    add("/accounts/","post","Create account",body={"type":"object","required":["workspace_id","label","provider"],"properties":{"workspace_id":{"type":"string","format":"uuid"},"label":{"type":"string"},"provider":{"type":"string","enum":["manus","mock"]}}},success="201")
    for op in ("connect","check","disconnect"):add("/accounts/{account_id}/"+op+"/","post",op+" account")
    add("/accounts/{account_id}/keys/","get","List local API keys")
    add("/accounts/{account_id}/keys/","post","Issue key once",body={"type":"object","required":["name","scopes"],"properties":{"name":{"type":"string"},"scopes":{"type":"array","items":{"type":"string"}},"expires_at":{"type":"string","format":"date-time"}}},success="201")
    add("/keys/{key_id}/revoke/","post","Revoke one key")
    add("/projects/","get","List projects")
    add("/conversations/","get","List conversations")
    add("/conversations/","post","Create conversation",body={"type":"object","required":["account_id"],"properties":{"account_id":{"type":"string","format":"uuid"},"title":{"type":"string"}}},success="201")
    add("/conversations/{conversation_id}/","get","Conversation history")
    add("/tasks/","get","List tasks",both)
    add("/tasks/","post","Queue task",both,taskbody,"202",True)
    add("/tasks/{task_id}/","get","Task status",both)
    add("/tasks/{task_id}/messages/","post","Follow-up (mock available)",both,taskbody,"202",True)
    add("/tasks/{task_id}/events/","get","SSE cursor replay",both)
    add("/tasks/{task_id}/cancel/","post","Cancel queued task",both,success="202")
    add("/tasks/{task_id}/artifacts/","get","List private artifacts",both)
    add("/artifacts/{artifact_id}/download/","get","Download authorized file",both)
    add("/artifacts/{artifact_id}/delete/","post","Logically delete artifact",both)
    add("/uploads/","get","List conversation draft inputs",both)
    paths["/uploads/"]["get"]["parameters"]=[{"name":"conversation_id","in":"query","required":True,"schema":{"type":"string","format":"uuid"}}]
    add("/uploads/","post","Quarantine file",both,success="201")
    add("/uploads/{artifact_id}/","get","Check input scan status",both)
    paths["/uploads/"]["post"]["requestBody"]={"required":True,"content":{"multipart/form-data":{"schema":{"type":"object","required":["file"],"oneOf":[{"required":["task_id"]},{"required":["conversation_id"]}],"properties":{"task_id":{"type":"string","format":"uuid"},"conversation_id":{"type":"string","format":"uuid"},"file":{"type":"string","format":"binary"}}}}}}
    add("/dashboard/","get","User dashboard")
    add("/admin/users/","get","Admin user list")
    add("/admin/users/","post","Admin create user",success="201")
    add("/admin/users/{user_id}/","patch","Suspend or activate user")
    add("/admin/overview/","get","Admin overview")
    add("/admin/audit/","get","Sanitized audit")
    add("/admin/quotas/","get","Quota settings")
    add("/admin/quotas/","post","Update quota")
    add("/webhooks/","get","List webhook subscriptions")
    add("/webhooks/","post","Create opted-in webhook",success="201")
    return {"openapi":"3.0.3","info":{"title":"ManusAsync API","version":"0.1.0","description":"Authorized asynchronous tasks. Mock outputs are synthetic; real capabilities require live acceptance."},"servers":[{"url":"/ManusAsync/api/v1"}],"paths":paths,"components":{"securitySchemes":{"Session":{"type":"apiKey","in":"cookie","name":"sessionid"},"Bearer":{"type":"http","scheme":"bearer"}}}}

@require_GET
def schema(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    return JsonResponse(build_schema())

@require_GET
def docs(request):
    if not request.user.is_authenticated:return error("UNAUTHORIZED","ابتدا وارد شوید",401)
    return HttpResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>ManusAsync API</title><link rel="stylesheet" href="/ManusAsync/swagger-ui/swagger-ui.css"></head><body><div id="swagger-ui"></div><script src="/ManusAsync/swagger-ui/swagger-ui-bundle.js"></script><script src="/ManusAsync/swagger-ui/init.js"></script></body></html>""")
