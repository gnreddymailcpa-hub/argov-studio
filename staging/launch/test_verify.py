import unittest
from unittest.mock import patch
import verify


class LaunchChecks(unittest.TestCase):
    def setUp(self):
        self.headers = {
            "Content-Security-Policy": "base-uri 'none'; object-src 'none'; frame-ancestors 'self'",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
            "Strict-Transport-Security": "max-age=31536000",
        }

    def test_production(self):
        self.assertTrue(all(verify.policy(self.headers, set(), True).values()))
        for key in self.headers:
            reduced = self.headers.copy()
            del reduced[key]
            self.assertFalse(all(verify.policy(reduced, set(), True).values()))
        self.headers["Strict-Transport-Security"] = "max-age=0"
        self.assertFalse(verify.hsts(self.headers))

    def test_embedding(self):
        origin = "https://app.emergent.sh"
        self.headers["Content-Security-Policy"] += " " + origin
        self.assertTrue(all(verify.policy(self.headers, {origin}, False).values()))
        self.assertFalse(verify.policy(self.headers, set(), True)["framing"])
        self.headers["Content-Security-Policy"] += " *"
        self.assertFalse(verify.policy(self.headers, {origin}, False)["framing"])

    def test_targets(self):
        for target in ("http://host", "https://a@b", "https://host/path", "https://*.example.com"):
            self.assertFalse(verify.valid_origin(target))

    @patch("verify.http.client.HTTPConnection")
    def test_redirect(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 308
        response.getheader.return_value = "https://example.invalid/"
        self.assertTrue(verify.redirects("example.invalid"))
        response.getheader.return_value = "https://other.invalid/"
        self.assertFalse(verify.redirects("example.invalid"))


if __name__ == "__main__":
    unittest.main()
