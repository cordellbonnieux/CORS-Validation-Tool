import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from scripts import FetchCaller, FetchExtractor, FetchValidator

TESTBED = Path(__file__).parent.parent / "testbed"
sys.path.insert(0, str(TESTBED))

from serve import PAGE_ORIGIN, start_servers

OPTIONS = {
    "getPreflightOk": {"headers": {"X-Token": "abc"}},
    "getCredsOk": {"credentials": "include"},
    "getNoCors": {"mode": "no-cors"},
    "getBadPreflight": {"headers": {"X-Token": "abc"}},
    "getCredsWildcard": {"credentials": "include"},
    "getCredsNoFlag": {"credentials": "include"},
}

KNOWN_GAPS = {"getPreflightOk", "getRedirectOk"}


class TestbedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers = start_servers()

    @classmethod
    def tearDownClass(cls):
        for server in cls.servers:
            server.shutdown()
            server.server_close()

    def test_outcomes_match_chrome(self):
        recorded = json.loads((TESTBED / "expected.json").read_text())["results"]
        expected = {row["name"]: row["outcome"] for row in recorded if row["origin"] == PAGE_ORIGIN}
        logs = FetchExtractor(TESTBED / "app").extract()
        self.assertEqual({log.parent_function_name for log in logs}, set(expected))

        caller = FetchCaller(PAGE_ORIGIN)
        validator = FetchValidator()
        for log in logs:
            name = log.parent_function_name
            with self.subTest(name), redirect_stdout(io.StringIO()):
                result = caller.call(log.endpoint, OPTIONS.get(name, {}))
                outcome = validator.classify_cors_outcome(result)[0]
                if name in KNOWN_GAPS:
                    self.assertNotEqual(outcome, expected[name], f"{name} now matches Chrome. Remove it from KNOWN_GAPS.")
                else:
                    self.assertEqual(outcome, expected[name])


if __name__ == "__main__":
    unittest.main()
