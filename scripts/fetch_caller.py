from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx

CORS_SAFELISTED_METHODS = {"GET", "HEAD", "POST"}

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
    preflight_completed: bool = True
    preflight_status: int = None
    preflight_headers: dict[str, str] = field(default_factory=dict)
    completed: bool = False
    status: int = None
    headers: dict[str, str] = field(default_factory=dict)
    body: str = None
    error_name: str = ""
    error_message: str = ""
    redirect_chain: list[str] = field(default_factory=list)
    redirect_cross_origin: bool = False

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
            requested_headers=headers.copy(),
            redirect_chain=[url],
        )

        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                current_url = url
                current_origin = get_origin(url)
                previous_origin = self.origin
                request_body = body

                for _ in range(20):
                    cross_origin = current_origin != self.origin

                    if mode == "same-origin" and cross_origin:
                        result.error_name = "SameOriginViolation"
                        result.error_message = "Request mode prohibits this cross-origin URL."
                        return result

                    conn_headers = headers.copy()
                    if cross_origin or method not in {"GET", "HEAD"}:
                        conn_headers["origin"] = (
                            "null" if len(result.redirect_chain) > 1 and current_origin != self.origin
                            else self.origin
                        )

                    unsafe_method = method not in CORS_SAFELISTED_METHODS
                    unsafe_headers = any(
                        name not in {"accept", "accept-language", "content-language", "content-type"}
                        or (name == "content-type" and value.lower().split(";", 1)[0].strip()
                            not in {"application/x-www-form-urlencoded", "multipart/form-data", "text/plain"})
                        for name, value in headers.items()
                    )
                    if cross_origin and (unsafe_method or unsafe_headers):
                        preflight_headers = {
                            "origin": "null" if len(result.redirect_chain) > 1 else self.origin,
                            "access-control-request-method": method,
                        }
                        if headers:
                            preflight_headers["access-control-request-headers"] = ", ".join(headers)

                        response = client.request("OPTIONS", current_url, headers=preflight_headers)
                        result.preflight_completed = response.status_code in {200, 204}
                        result.preflight_status = response.status_code
                        result.preflight_headers = dict(response.headers)

                        allowed_methods_value = result.preflight_headers.get(
                            "access-control-allow-methods", ""
                        )
                        allowed_methods = {
                            name.strip().upper()
                            for name in allowed_methods_value.split(",")
                            if name.strip()
                        }
                        allowed_headers_value = result.preflight_headers.get(
                            "access-control-allow-headers", ""
                        )
                        allowed_headers = {
                            name.strip().lower()
                            for name in allowed_headers_value.split(",")
                            if name.strip()
                        }
                        method_allowed = (
                            method in CORS_SAFELISTED_METHODS
                            or "*" in allowed_methods
                            or method in allowed_methods
                        )
                        headers_allowed = "*" in allowed_headers or all(
                            name in allowed_headers for name in headers
                        )

                        if not result.preflight_completed or not method_allowed or not headers_allowed:
                            result.error_name = "CorsPreflightFailure"
                            result.error_message = "The cross-origin preflight response did not permit the request."
                            return result

                    response = client.request(
                        method,
                        current_url,
                        headers=conn_headers,
                        content=request_body,
                    )

                    if response.status_code in {301, 302, 303, 307, 308} and "location" in response.headers:
                        location = response.headers["location"]
                        next_url = urljoin(current_url, location)
                        next_origin = get_origin(next_url)
                        if next_origin != current_origin:
                            result.redirect_cross_origin = True

                        result.redirect_chain.append(next_url)
                        current_url = next_url
                        current_origin = next_origin
                        previous_origin = current_origin

                        if response.status_code in {302, 303}:
                            method = "GET"
                            request_body = None
                            conn_headers.pop("content-type", None)
                        continue

                    break
                else:
                    result.error_name = "TooManyRedirects"
                    result.error_message = "The fetch exceeded 20 redirects."
                    return result

            result.completed = True
            result.requested_url = current_url
            result.method = method
            result.status = response.status_code
            result.headers = dict(response.headers)
            result.body = response.text
        except httpx.RequestError as error:
            result.error_name = type(error).__name__
            result.error_message = str(error)

        return result        