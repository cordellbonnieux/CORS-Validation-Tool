import tempfile
import unittest
from pathlib import Path

from scripts import FetchExtractor


class FetchExtractorTests(unittest.TestCase):
    def test_resolves_constants_in_call_argument_and_preserves_options(self):
        source = """
const APIKey = "test-key";
const city = document.querySelector(".search-box input").value;
fetch(`https://example.test/weather?q=${city}&appid=${APIKey}`, {headers: {Accept: "application/json"}});
"""

        with tempfile.TemporaryDirectory() as project_dir:
            Path(project_dir, "index.js").write_text(source, encoding="utf-8")

            [result] = FetchExtractor(project_dir).extract()

        resolved_url = "https://example.test/weather?q=${city}&appid=test-key"
        self.assertEqual(result.endpoint, resolved_url)
        self.assertEqual(
            result.call_arguments,
            [resolved_url, '{headers: {Accept: "application/json"}}'],
        )
        self.assertEqual(result.unresolved_parameters, ["city"])


if __name__ == "__main__":
    unittest.main()
