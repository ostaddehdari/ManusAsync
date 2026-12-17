"""Read-only HTTP routing probe; does not authenticate or contact the provider."""
import argparse
from html.parser import HTMLParser
import json
import re
import urllib.error
import urllib.parse
import urllib.request

PREFIX = "/ManusAsync/"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.assets.append((attrs["src"], "javascript"))
        if tag == "link" and attrs.get("rel") == "stylesheet" and attrs.get("href"):
            self.assets.append((attrs["href"], "text/css"))

def validate_base(base):
    parts = urllib.parse.urlsplit(base)
    if (parts.path != PREFIX or not parts.hostname or parts.username is not None
        or parts.password is not None or parts.fragment or parts.query
        or (parts.scheme != "https" and not (parts.scheme=="http" and parts.hostname in ("localhost","127.0.0.1","::1")))):
        raise ValueError("Require exact /ManusAsync/ HTTPS URL (HTTP loopback only)")
    return parts.scheme + "://" + parts.netloc

def read(origin, path):
    opener=urllib.request.build_opener(NoRedirect())
    try:
        response=opener.open(origin+path,timeout=10)
    except urllib.error.HTTPError as error:
        response=error
    with response:
        data=response.read(12_000_001)
        if len(data)>12_000_000:
            raise ValueError("Response too large")
        return response.status,response.headers.get_content_type(),data

def probe(base):
    origin=validate_base(base)
    def get(path, status, mime):
        actual,ctype,data=read(origin,path)
        if actual!=status or mime not in ctype:
            raise ValueError("Unexpected status or content type at " + path)
        return data
    for endpoint,key in (("health","ok"),("ready","ready")):
        value=json.loads(get(PREFIX+"api/"+endpoint+"/",200,"application/json"))
        if value.get("status")!=key or (endpoint=="health" and value.get("service")!="manusasync"):
            raise ValueError("Unexpected service identity/readiness")
    index=get(PREFIX,200,"text/html")
    if b"ManusAsync" not in index or b'id="root"' not in index:
        raise ValueError("Wrong application shell")
    if get(PREFIX+"conversations/probe",200,"text/html")!=index:
        raise ValueError("SPA deep-link not routed to application shell")
    parser=Assets()
    parser.feed(index.decode("utf-8"))
    if not any(t=="javascript" for _,t in parser.assets):
        raise ValueError("Script asset not found")
    for path,mime in parser.assets:
        if not re.fullmatch(r"/ManusAsync/assets/[A-Za-z0-9_.-]+",path):
            raise ValueError("Asset URL is not scoped to application")
        if not get(path,200,mime):
            raise ValueError("Empty asset")
    for endpoint in ("v1/me/","docs/","schema/"):
        get(PREFIX+"api/"+endpoint,401,"application/json")
    csrf=json.loads(get(PREFIX+"api/v1/auth/csrf/",200,"application/json"))
    if not isinstance(csrf.get("csrfToken"),str) or not csrf["csrfToken"]:
        raise ValueError("CSRF endpoint missing token")
    print("PASS: health, readiness, SPA/deep-link/assets, anonymous API denial, CSRF; no authenticated acceptance")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("base")
    args=parser.parse_args()
    try:
        probe(args.base)
    except (ValueError,OSError,TypeError,KeyError) as error:
        # Avoid printing response payloads, private URLs, headers or cookies.
        print("FAIL: staging routing/identity probe did not pass")
        raise SystemExit(1) from None
