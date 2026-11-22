from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx

def get_origin(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError(f"Expected an HTTP(S) URL: {url}")

    host = parts.hostname.lower()
    if ":" in host:
        host = f"[{host}]"

    port = parts.port
    default_port = 80 if parts.scheme == "http" else 443
    suffix = f":{port}" if port and port != default_port else ""
    return f"{parts.scheme}://{host}{suffix}"

@dataclass
class FetchResult:
    requested_url: str
    origin: str
    method: str
    mode: str
    credentials: str
    requested_headers: dict[str, str] = field(default_factory=dict)
    completed: bool = False
    status: int = None
    headers: dict[str, str] = field(default_factory=dict)
    body: str = None
    error_name: str = ""
    error_message: str = ""

class FetchCaller:
    def __init__(self, page_url, timeout: float = 10.0):
        self.page_url = page_url
        self.origin = get_origin(page_url)
        self.timeout = timeout

    def call(self, url: str, options: dict = None) -> FetchResult:
        options = options or {}
        supported = {"method", "headers", "body", "mode", "credentials"}
        unsupported = set(options) - supported
        if unsupported:
            raise ValueError(f"Unsupported fetch options: {sorted(unsupported)}")

        if not url or "${" in url:
            raise ValueError("URL is missing or contains endpoint parameters.")

        url = urljoin(self.page_url, url)
        get_origin(url)
        method = options.get("method", "GET").upper()
        mode = options.get("mode", "cors")
        credentials = options.get("credentials", "same-origin")

        if mode not in {"cors", "no-cors", "same-origin"}:
            raise ValueError(f"Unsupported mode: {mode}")
        if credentials not in {"omit", "same-origin", "include"}:
            raise ValueError(f"Unsupported credentials mode: {credentials}")

        raw_headers = options.get("headers", {})
        if not isinstance(raw_headers, dict):
            raise ValueError("Header must be a JSON object.")

        if not all(isinstance(key, str) and isinstance(value, str) for key, value in raw_headers.items()):
            raise ValueError("Header names and values must be strings.")

        headers = { key.lower(): value for key, value in raw_headers.items()}

        if {"origin", "host", "cookie"} & headers.keys():
            raise ValueError("Origin, Host, and Cookie are not supported as supplied headers.")

        body = options.get("body")
        if body is not None and not isinstance(body, str):
            raise ValueError("Current version supports string request bodies only.")

        if body is not None and method in {"GET", "HEAD"}:
            raise ValueError("GET and HEAD requests cannot have a fetch body.")

        if body is not None:
            headers.setdefault("content-type", "text/plain;charset=UTF-8")

        result = FetchResult(
            requested_url=url,
            origin=self.origin,
            method=method,
            mode=mode,
            credentials=credentials,
            requested_headers=headers.copy()
        )

        cross_origin = get_origin(url) != self.origin

        if mode == "same-origin" and cross_origin:
            result.error_name = "SameOriginViolation"
            result.error_message = "Request mode prohibits this cross-origin URL."
            return result

        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                conn_headers = headers.copy()
                if cross_origin or method not in {"GET", "HEAD"}:
                    conn_headers["origin"] = self.origin

                response = client.request(method, url, headers=conn_headers, content=body)
            result.completed = True
            result.status = response.status_code
            result.headers = dict(response.headers)
            result.body = response.text
        except httpx.RequestError as error:
            result.error_name = type(error).__name__
            result.error_message = str(error)

        return result        