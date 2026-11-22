import unittest

from scripts import Finding, cors_outcome


def finding(code, severity="error"):
    return Finding(code, severity, "")


class CorsOutcomeTests(unittest.TestCase):
    def test_no_findings_is_pass(self):
        self.assertEqual(cors_outcome([]), ("pass", ""))

    def test_info_finding_is_still_pass(self):
        self.assertEqual(cors_outcome([finding("session_not_reproduced", "info")]), ("pass", ""))

    def test_origin_missing_is_outcome_2(self):
        self.assertEqual(cors_outcome([finding("cors_origin_missing")]), ("2", "Server"))

    def test_credentials_wildcard_is_outcome_5(self):
        findings = [finding("cors_credentials_wildcard"), finding("cors_credentials_not_allowed")]
        self.assertEqual(cors_outcome(findings), ("5", "Client & Server misalignment"))

    def test_no_cors_is_outcome_1(self):
        self.assertEqual(cors_outcome([finding("opaque_response_expected", "warning")]), ("1", "Client"))

    def test_unchecked_redirect_is_unknown(self):
        self.assertEqual(cors_outcome([finding("redirect_not_checked", "warning")]), ("unknown", ""))

    def test_failed_request_is_unknown(self):
        self.assertEqual(cors_outcome([finding("request_failed")]), ("unknown", ""))


if __name__ == "__main__":
    unittest.main()
