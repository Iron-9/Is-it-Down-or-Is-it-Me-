"""
serve.py - Development server for the isitme frontend.

Serves static files from the ./frontend directory and proxies API requests
(/register, /request) to the FastAPI backend at localhost:8000.

This avoids CORS issues without modifying the backend.

Usage:
    python serve.py [--port 3000] [--backend http://localhost:8000]
"""

import argparse
import http.server
import json
import os
import urllib.parse
import urllib.request
import urllib.error

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
PROXY_PATHS = ("/register", "/request")


def make_handler(backend_url: str):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

        def do_GET(self):
            if self._is_proxy_path():
                self._proxy("GET")
            else:
                super().do_GET()

        def do_POST(self):
            if self._is_proxy_path():
                self._proxy("POST")
            else:
                self.send_error(405, "Method Not Allowed")

        def _is_proxy_path(self) -> bool:
            parsed = urllib.parse.urlparse(self.path)
            return any(parsed.path == p or parsed.path.startswith(p + "?") for p in PROXY_PATHS)

        def _proxy(self, method: str):
            target_url = backend_url.rstrip("/") + self.path
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length) if content_length > 0 else None

            req = urllib.request.Request(target_url, data=body, method=method)
            req.add_header("Content-Type", self.headers.get("Content-Type", "application/json"))

            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    resp_body = resp.read()
                    self.send_response(resp.status)
                    self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                    self.send_header("Content-Length", str(len(resp_body)))
                    self.end_headers()
                    self.wfile.write(resp_body)
            except urllib.error.HTTPError as e:
                resp_body = e.read()
                self.send_response(e.code)
                self.send_header("Content-Type", e.headers.get("Content-Type", "application/json"))
                self.send_header("Content-Length", str(len(resp_body)))
                self.end_headers()
                self.wfile.write(resp_body)
            except urllib.error.URLError as e:
                error_msg = json.dumps({"detail": f"Backend unreachable: {e.reason}"}).encode()
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(error_msg)))
                self.end_headers()
                self.wfile.write(error_msg)
            except Exception as e:
                error_msg = json.dumps({"detail": f"Proxy error: {str(e)}"}).encode()
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(error_msg)))
                self.end_headers()
                self.wfile.write(error_msg)

        def log_message(self, format, *args):
            path = args[0] if args else ""
            is_proxy = any(p in str(path) for p in PROXY_PATHS)
            prefix = "[proxy]" if is_proxy else "[static]"
            print(f"  {prefix} {format % args}")

    return Handler


def main():
    parser = argparse.ArgumentParser(description="isitme frontend dev server")
    parser.add_argument("--port", type=int, default=3000, help="Port to listen on (default: 3000)")
    parser.add_argument("--backend", type=str, default="http://localhost:8000",
                        help="Backend API URL (default: http://localhost:8000)")
    args = parser.parse_args()

    handler = make_handler(args.backend)
    server = http.server.HTTPServer(("0.0.0.0", args.port), handler)

    print(f"  isitme frontend server")
    print(f"  Frontend:  http://localhost:{args.port}")
    print(f"  Backend:   {args.backend}")
    print(f"  Serving:   {FRONTEND_DIR}")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Shutting down.")
        server.shutdown()


if __name__ == "__main__":
    main()
