import json
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

PAGE_ORIGIN = "http://localhost:8000"
OTHER_ORIGIN = "http://localhost:9001"
APP_DIR = Path(__file__).parent / "app"

ALLOW_PAGE = {"Access-Control-Allow-Origin": PAGE_ORIGIN}

ROUTES = {
    "/ok": {
        "headers": ALLOW_PAGE,
    },
    "/preflight-ok": {
        "headers": ALLOW_PAGE,
        "preflight": {**ALLOW_PAGE, "Access-Control-Allow-Headers": "X-Token"},
    },
    "/exposed-header": {
        "headers": {**ALLOW_PAGE, "X-Version": "1.2.3", "Access-Control-Expose-Headers": "X-Version"},
    },
    "/creds-ok": {
        "headers": {**ALLOW_PAGE, "Access-Control-Allow-Credentials": "true"},
    },
    "/redirect-ok": {
        "headers": ALLOW_PAGE,
        "redirect": OTHER_ORIGIN + "/cors-target",
    },
    "/no-origin": {
        "headers": {},
    },
    "/wrong-origin": {
        "headers": {"Access-Control-Allow-Origin": "https://example.com"},
    },
    "/bad-preflight": {
        "headers": ALLOW_PAGE,
        "preflight": ALLOW_PAGE,
    },
    "/hidden-header": {
        "headers": {**ALLOW_PAGE, "X-Version": "1.2.3"},
    },
    "/creds-wildcard": {
        "headers": {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Credentials": "true"},
    },
    "/creds-no-flag": {
        "headers": ALLOW_PAGE,
    },
    "/redirect": {
        "headers": ALLOW_PAGE,
        "redirect": OTHER_ORIGIN + "/no-cors-target",
    },
}

# After a redirect to another origin, the browser sends "Origin: null", so this must be "*".
OTHER_ROUTES = {
    "/cors-target": {"headers": {"Access-Control-Allow-Origin": "*"}},
    "/no-cors-target": {"headers": {}},
}


class ApiHandler(BaseHTTPRequestHandler):
    routes = ROUTES
    name = "api"

    def do_OPTIONS(self):
        route = self.routes.get(self.path)
        if route is None:
            self.reply(404, {})
        else:
            self.reply(204, route.get("preflight", {}))

    def do_GET(self):
        route = self.routes.get(self.path)
        if route is None:
            self.reply(404, {})
        elif "redirect" in route:
            self.reply(302, {**route["headers"], "Location": route["redirect"]})
        else:
            self.reply(200, route["headers"], body={"route": self.path, "server": self.name})

    def reply(self, status, headers, body=None):
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        line = f"[{self.name}] {self.command:7} {self.path:16} Origin: {self.headers.get('Origin', '-')}"
        if self.command == "OPTIONS":
            line += f"  (preflight asks to send headers: {self.headers.get('Access-Control-Request-Headers', '-')})"
        if self.headers.get("Cookie"):
            line += "  (with cookies)"
        print(line, flush=True)


class OtherHandler(ApiHandler):
    routes = OTHER_ROUTES
    name = "other"


class PageHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):
        pass


def start_servers():
    servers = [
        ThreadingHTTPServer(("localhost", 8000), PageHandler),
        ThreadingHTTPServer(("localhost", 9000), ApiHandler),
        ThreadingHTTPServer(("localhost", 9001), OtherHandler),
    ]
    for server in servers:
        Thread(target=server.serve_forever, daemon=True).start()
    return servers


def main():
    start_servers()
    print("Open http://localhost:8000 (not 127.0.0.1, which is a different origin).")
    print("API: http://localhost:9000   Redirect target: http://localhost:9001")
    print("Press Ctrl+C to stop.\n", flush=True)
    try:
        Event().wait()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
