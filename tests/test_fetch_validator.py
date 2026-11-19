import unittest

from scripts import FetchResult, FetchValidator

class FetchValidatorTests(unittest.TestCase):
    def setUp(self):
        self.validator = FetchValidator()
        self.result = FetchResult(
            requested_url="http://localhost:9000/users",
            origin="http://localhost:8000",
            method="GET",
            mode="cors",
            credentials="omit",
            completed=True,
            status=200,
            headers={
                "access-control-allow-origin": "http://localhost:8000",
            },
            body='{"name": "Aidan"}',
        )

    def codes(self, **kwargs):
        findings = self.validator.validate(self.result, **kwargs)
        return {finding.code for finding in findings}

    def test_matching_origin_has_no_errors(self):
        findings = self.validator.validate(self.result)
        self.assertFalse(any(finding.severity == "error" for finding in findings))

    def test_missing_cors_header(self):
        self.result.headers = {}
        self.assertIn("cors_origin_missing", self.codes())

    def test_credentials_with_wildcard(self):
        self.result.credentials = "include"
        self.result.headers = {"access-control-allow-origin": "*", "access-control-allow-credentials": "true"}
        self.assertIn("cors_credentials_wildcard", self.codes())

    def test_http_error(self):
        self.result.status = 404
        self.assertIn("http_error", self.codes())

    def test_missing_response_property(self):
        codes = self.codes(expected_props=["name", "email"])
        self.assertIn("missing_property", codes)

    def test_failed_request(self):
        self.result.completed = False
        self.result.error_name = "ConnectError"
        self.result.error_message = "Connection refused"
        self.assertIn("request_failed", self.codes())

if __name__ == "__main__":
    unittest.main()