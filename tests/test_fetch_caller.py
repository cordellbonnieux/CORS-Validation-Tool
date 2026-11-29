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

    @patch("scripts.fetch_caller.httpx.Client")
    def test_get_with_custom_header_does_not_require_get_in_allow_methods(self, mock_client):
        client = mock_client.return_value.__enter__.return_value
        client.request.side_effect = [
            httpx.Response(204, headers={
                "Access-Control-Allow-Headers": "X-Token",
            }),
            httpx.Response(200, text="OK"),
        ]

        caller = FetchCaller("http://localhost:8000")
        result = caller.call(
            "http://localhost:9000/users",
            {"method": "GET", "headers": {"X-Token": "abc"}},
        )

        self.assertTrue(result.completed)
        self.assertTrue(result.preflight_completed)
        self.assertEqual(client.request.call_args_list[0].args[0], "OPTIONS")

    @patch("scripts.fetch_caller.httpx.Client")
    def test_unsafe_method_still_requires_allow_methods(self, mock_client):
        client = mock_client.return_value.__enter__.return_value
        client.request.return_value = httpx.Response(204, headers={
            "Access-Control-Allow-Methods": "POST",
        })

        caller = FetchCaller("http://localhost:8000")
        result = caller.call(
            "http://localhost:9000/users",
            {"method": "DELETE"},
        )

        self.assertFalse(result.completed)
        self.assertEqual(result.error_name, "CorsPreflightFailure")

    @patch("scripts.fetch_caller.httpx.Client")
    def test_cross_origin_redirect_follows_to_final_response(self, mock_client):
        client = mock_client.return_value.__enter__.return_value
        client.request.side_effect = [
            httpx.Response(302, headers={"Location": "http://localhost:9001/cors-target"}),
            httpx.Response(200, headers={"Access-Control-Allow-Origin": "*"}, text="OK"),
        ]

        caller = FetchCaller("http://localhost:8000")
        result = caller.call("http://localhost:9000/redirect")

        self.assertTrue(result.completed)
        self.assertTrue(result.redirect_cross_origin)
        self.assertEqual(
            result.requested_url,
            "http://localhost:9001/cors-target",
        )
        self.assertEqual(client.request.call_count, 2)

if __name__ == "__main__":
    unittest.main()