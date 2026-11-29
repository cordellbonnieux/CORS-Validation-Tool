import json
from dataclasses import dataclass
from .fetch_caller import FetchResult, get_origin

@dataclass
class Finding:
    code: str
    severity: str
    msg: str

class FetchValidator:
    OUTCOMES = {
        "pass": ("Pass", "No CORS block was detected."),
        "1": ("1 - Improper Client Configuration", "The request used no-cors and returned an opaque response."),
        "2": ("2 - Origin Not Allowed by Server", "The server did not allow the application's origin."),
        "3": ("3 - Preflight Failure", "The server's OPTIONS preflight did not permit the actual request."),
        "4": ("4 - Restricted Response Headers", "The response succeeded, but a response header was not exposed."),
        "5": ("5 - Credential Mismatch", "The credential policy conflicted between the client and server."),
        "6": ("6 - Multi-Origin Redirection Failure", "The redirect chain was not permitted across origins."),
        "7": ("7 - Local file:// (null) Origin", "The request originated from a null/local-file origin."),
    }

    def classify_cors_outcome(self, result: FetchResult) -> tuple[str, str, str]:
        if not result.completed:
            if result.error_name == "CorsPreflightFailure":
                title, description = self.OUTCOMES["3"]
                return "3", title, description
            if "null" in result.origin.lower() or result.origin.startswith("file:"):
                title, description = self.OUTCOMES["7"]
                return "7", title, description

        if (
            result.status in {301, 302, 303, 307, 308}
            and "location" in result.headers
            and not result.redirect_chain
        ):
            title, description = self.OUTCOMES["6"]
            return "6", title, description

        if result.mode == "no-cors":
            title, description = self.OUTCOMES["1"]
            return "1", title, description

        if result.credentials == "include":
            allowed_credentials = result.headers.get("access-control-allow-credentials")
            allowed_origin = result.headers.get("access-control-allow-origin")
            if allowed_credentials != "true" or allowed_origin == "*":
                title, description = self.OUTCOMES["5"]
                return "5", title, description

        findings = self.validate_cors(result) if (
            result.completed
            and get_origin(result.requested_url) != result.origin
        ) else []
        codes = {finding.code for finding in findings}

        if "cors_origin_missing" in codes or "cors_origin_mismatch" in codes:
            if result.redirect_cross_origin:
                title, description = self.OUTCOMES["6"]
                return "6", title, description
            title, description = self.OUTCOMES["2"]
            return "2", title, description

        cross_origin_headers = {
            name for name in result.headers
            if name not in {"access-control-allow-origin", "access-control-allow-credentials",
                            "access-control-expose-headers"}
        }
        exposed_headers = {
            name.strip().lower()
            for name in result.headers.get("access-control-expose-headers", "").split(",")
            if name.strip()
        }
        hidden_headers = [
            name for name in cross_origin_headers
            if name.startswith("x-") and name not in exposed_headers
        ]
        if get_origin(result.requested_url) != result.origin and hidden_headers:
            title, description = self.OUTCOMES["4"]
            return "4", title, description

        title, description = self.OUTCOMES["pass"]
        return "pass", title, description

    def validate(self, result: FetchResult, expected_props: list[str] = None) -> list[Finding]: 
        findings = []

        if not result.completed:
            return [Finding("request_failed", "error", f"{result.error_name}: {result.error_message}.")]
        
        if result.status is not None and result.status >= 400:
            findings.append(Finding("http_error", "error", f"Server returned HTTP {result.status}."))

        if result.status in {301, 302, 303, 307, 308} and "location" in result.headers:
            findings.append(Finding("redirect_not_checked", "warning", f"Response directs to {result.headers['location']}.\nThe redirect chain has not been validated."))
            return findings

        cross_origin = get_origin(result.requested_url) != result.origin
        if cross_origin:
            findings.extend(self.validate_cors(result))

        if result.credentials == "include":
            findings.append(Finding("session_not_reproduced", "info", "Credentials policy was inspected, but not browser login session or cookies were supplied."))

        if expected_props is not None:
            findings.extend(self.validate_properties(result.body, expected_props))

        return findings
        
    def validate_cors(self, result: FetchResult) -> list[Finding]:
        if result.mode == "no-cors":
            return [Finding("opaque_response_expected", "warning", "A browser would expose an opaque response if this cross-origin no-cors request succeeds.\nHTTPX's readable response does not establish browser access.\nBrowser restrictions on no-cors request options are not modeled.")]

        findings = []
        allowed_origin = result.headers.get("access-control-allow-origin")
        allowed_credentials = result.headers.get("access-control-allow-credentials")
        includes_credentials = result.credentials == "include"

        if allowed_origin is None:
            findings.append(Finding("cors_origin_missing", "error", "Response has no Access-Control-Allow-Origin header."))
        elif allowed_origin == "*" and includes_credentials:
            findings.append(Finding("cors_credentials_wildcard", "error", "Wildcard allowed origin is incompatible with credentials='include'."))
        elif allowed_origin not in ("*", result.origin):
            findings.append(Finding("cors_origin_mismatch", "error", f"Server allows {allowed_origin!r}, but the application origin is {result.origin!r}."))

        if includes_credentials and allowed_credentials != "true":
            findings.append(Finding("cors_credentials_not_allowed", "error", "Credentials mode requires:\nAccess-Control-Allow-Credentials: true "))

        return findings

    def validate_properties(self, body: str | None, expected_props: list[str]) -> list[Finding]:
        try:
            if body is not None:
                payload = json.loads(body)
            else:
                payload = None
        except json.JSONDecodeError:
            return [Finding("invalid_json", "error", "Expected a JSON response.")]

        if not isinstance(payload, dict):
            return [Finding("unsupported_shape", "warning", "Propert validation requires a JSON object.")]

        expected = set(expected_props)
        actual = set(payload)
        findings = [Finding("missing_property", "error", f"Expected response property is missing: {name}") for name in sorted(expected-actual)]
        findings.extend(Finding("extra_property", "info", f"Returned property '{name}' was not expected.") for name in sorted(actual-expected))

        return findings