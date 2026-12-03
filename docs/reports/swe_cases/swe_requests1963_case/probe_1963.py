import sys

sys.path.insert(0, r"D:\Meta-DGTF-道生三阶模型\dgtf_memory\evals\work\repo_swe1963")
import requests
from requests.adapters import HTTPAdapter
from requests.models import Response


class FakeRedirectAdapter(HTTPAdapter):
    def __init__(self):
        self.calls = []
        super().__init__()

    def send(self, request, **kwargs):
        self.calls.append(request.method)
        r = Response()
        r.request = request
        r.url = request.url
        if request.url.endswith("/next"):
            r.status_code = 200
        else:
            r.status_code = 303
            r.headers["Location"] = "http://x/next"
        return r


s = requests.Session()
a = FakeRedirectAdapter()
s.mount("http://", a)
resp = s.request("POST", "http://x/start", data="x", allow_redirects=True)
print("CALLS", a.calls)
print("RESP_REQUEST_METHOD", resp.request.method)
print("STATUS", resp.status_code)
