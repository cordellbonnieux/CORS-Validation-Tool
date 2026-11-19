import unittest
from unittest.mock import patch

import httpx

from scripts import FetchCaller

class FetchCallerTests(unittest.TestCase):
    @patch("scripts.fetch_caller.httpx.Client")
    def test_captures_response(self, mock_client):
        client = mock_client.return_value.__enter__.return_value
        client.request.return_value = httpx.Response(200, json={"name": "Aidan"})

        caller = FetchCaller("http://localhost:8000")
        result = caller.call("http://localhost:9000/users")

        self.assertTrue(result.completed)
        self.assertEqual(result.status, 200)
        self.assertIn("Aidan", result.body)
        self.assertEqual(client.request.call_args.kwargs["headers"]["origin"], "http://localhost:8000")

    @patch("scripts.fetch_caller.httpx.Client")
    def test_resolves_relative_url(self, mock_client):
        client = mock_client.return_value.__enter__.return_value
        client.request.return_value = httpx.Response(200, text="OK")

        caller = FetchCaller("http://localhost:8000/app/")
        result = caller.call("/users")

        self.assertEqual(result.requested_url, "http://localhost:8000/users")
        self.assertEqual(client.request.call_args.args[1], "http://localhost:8000/users")

    def test_rejects_unresolved_endpoint(self):
        caller = FetchCaller("http://localhost:8000")
        with self.assertRaises(ValueError):
            caller.call("http://localhost:9000/users/${id}")

if __name__ == "__main__":
    unittest.main()