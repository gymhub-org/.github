"""Send every call to Google to the fake server.

Python imports this module at startup when its folder is on ``PYTHONPATH``, so the services run
unchanged. It covers the three HTTP clients they use: requests, httplib2 and httpx.
"""
import os
from urllib.parse import urlsplit

_FAKE = os.environ["E2E_FAKE_URL"]


def _rewrite(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if not (host.endswith("googleapis.com") or host == "accounts.google.com"):
        return url
    query = f"?{parts.query}" if parts.query else ""
    return f"{_FAKE}/{host}{parts.path}{query}"


try:
    from requests.adapters import HTTPAdapter

    _send = HTTPAdapter.send

    def send(self, request, **kwargs):
        request.url = _rewrite(request.url)
        return _send(self, request, **kwargs)

    HTTPAdapter.send = send
except ImportError:
    pass

try:
    import httplib2

    _request = httplib2.Http.request

    def request(self, uri, *args, **kwargs):
        return _request(self, _rewrite(uri), *args, **kwargs)

    httplib2.Http.request = request
except ImportError:
    pass

try:
    import httpx

    def _redirect(request):
        url = str(request.url)
        target = _rewrite(url)
        if target != url:
            request.url = httpx.URL(target)
            request.headers["host"] = request.url.netloc.decode()

    _handle = httpx.HTTPTransport.handle_request
    _handle_async = httpx.AsyncHTTPTransport.handle_async_request

    def handle_request(self, request):
        _redirect(request)
        return _handle(self, request)

    async def handle_async_request(self, request):
        _redirect(request)
        return await _handle_async(self, request)

    httpx.HTTPTransport.handle_request = handle_request
    httpx.AsyncHTTPTransport.handle_async_request = handle_async_request
except ImportError:
    pass
