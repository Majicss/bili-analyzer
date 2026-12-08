import json

import simplejson
from django.utils.deprecation import MiddlewareMixin
from django.http.request import HttpRequest
from django.contrib.auth.models import User


class AccessTokenMiddleware(MiddlewareMixin):
    def process_request(self, request: HttpRequest):
        id_ = request.headers.get("access-token")
        if id_:
            user = User.objects.filter(id=id_).first()
            if user:
                request.user = user


class JsonMiddleware(MiddlewareMixin):
    def process_request(self, request: HttpRequest):
        """为 request.json 提供统一入口：POST 优先解析 JSON 请求体（勿用 if request.json 判真假）。"""
        try:
            if request.method == "POST":
                raw = getattr(request, "body", b"") or b""
                data = {}
                if raw:
                    ct = (request.META.get("CONTENT_TYPE") or "").lower()
                    if "application/json" in ct or raw[:1] in (b"{", b"["):
                        try:
                            parsed = json.loads(raw.decode("utf-8"))
                        except Exception:
                            try:
                                parsed = simplejson.loads(raw)
                            except Exception:
                                parsed = None
                        if isinstance(parsed, dict):
                            data = parsed
                    if not data and request.POST:
                        data = request.POST.dict()
                request.json = data
            else:
                request.json = request.GET
        except Exception:
            request.json = {}
