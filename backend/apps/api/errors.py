import uuid
import json
from django.http import JsonResponse

def envelope(code,message,status):
    return JsonResponse({"error":{"code":code,"message":message}},status=status)

def forbidden(request,exception=None):return envelope("FORBIDDEN","مجوز کافی نیست",403)
def not_found(request,exception=None):return envelope("NOT_FOUND","موردی یافت نشد",404)
def bad_request(request,exception=None):return envelope("BAD_REQUEST","درخواست نامعتبر است",400)
def server_error(request):return envelope("INTERNAL_ERROR","خطای داخلی سامانه",500)
def csrf_failure(request,reason=""):return envelope("CSRF_FAILED","نشست یا توکن امنیتی نامعتبر است",403)

class CorrelationMiddleware:
    def __init__(self,get_response):self.get_response=get_response
    def __call__(self,request):
        cid=str(uuid.uuid4())
        response=self.get_response(request)
        response["X-Correlation-ID"]=cid
        if response.status_code>=400 and not response.streaming and response.get("Content-Type","").startswith("application/json"):
            try:
                data=json.loads(response.content)
                if isinstance(data.get("error"),dict):
                    data["error"]["correlation_id"]=cid;response.content=json.dumps(data,ensure_ascii=False).encode()
                    response["Content-Length"]=str(len(response.content))
            except (ValueError,AttributeError):pass
        return response
