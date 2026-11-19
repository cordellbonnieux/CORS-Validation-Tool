import json
from dataclasses import dataclass
from .fetch_caller import FetchResult, get_origin

@dataclass
class Finding:
    code: str
    severity: str
    msg: str

class FetchValidator:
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