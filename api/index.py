"""
Vercel Python serverless entrypoint for the HEMOLINK FastAPI backend.
Restores the original /api/<subpath> when Vercel rewrites /api/:path* to /api/index?__vercel_path=:path*.
"""

from urllib.parse import parse_qsl, urlencode

from backend.main import app as _fastapi_app


class VercelPathMiddleware:
    """ASGI wrapper ensuring FastAPI always receives the full /api/... path on Vercel."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket"):
            query_bytes = scope.get("query_string") or b""
            query_str = query_bytes.decode("latin-1")
            pairs = parse_qsl(query_str, keep_blank_values=True)

            vercel_subpath = None
            filtered_pairs = []
            for k, v in pairs:
                if k == "__vercel_path":
                    vercel_subpath = v
                else:
                    filtered_pairs.append((k, v))

            current_path = scope.get("path") or "/"
            restored_path = current_path

            if vercel_subpath is not None:
                if current_path in ("/api/index", "/api/index.py", "/api", "/api/", "/"):
                    clean_sub = vercel_subpath.lstrip("/")
                    restored_path = f"/api/{clean_sub}" if clean_sub else "/api"
                new_qs = urlencode(filtered_pairs).encode("latin-1")
                scope = dict(scope)
                scope["path"] = restored_path
                scope["raw_path"] = restored_path.encode("utf-8")
                scope["query_string"] = new_qs
            elif current_path in ("/api/index", "/api/index.py"):
                headers = {k.lower(): v for k, v in (scope.get("headers") or [])}
                orig = (
                    headers.get(b"x-vercel-original-uri")
                    or headers.get(b"x-forwarded-uri")
                    or headers.get(b"x-original-url")
                    or b""
                ).decode("latin-1")
                if orig.startswith("/api/") and not orig.startswith("/api/index"):
                    clean_orig = orig.split("?", 1)[0]
                    scope = dict(scope)
                    scope["path"] = clean_orig
                    scope["raw_path"] = clean_orig.encode("utf-8")

        await self.app(scope, receive, send)


app = VercelPathMiddleware(_fastapi_app)
