import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from email.message import Message
import check


class Pilot(unittest.TestCase):
    def test_import(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            expected = {"file": hashlib.sha256(b"original").hexdigest()}
            self.assertTrue(check.verify(root, expected))
            path = root / "file"
            path.write_bytes(b"original")
            self.assertFalse(check.verify(root, expected))
            path.write_bytes(b"changed")
            self.assertTrue(check.verify(root, expected))
            path.rename(root/"alias")
            (root/"alias").write_bytes(b"original")
            path.symlink_to(root/"alias")
            self.assertTrue(check.verify(root, expected))

    @patch("check.http.client.HTTPSConnection")
    def test_anonymous(self, connection):
        res = connection.return_value.getresponse.return_value
        res.headers = Message()
        res.headers["Content-Type"] = "application/json"
        res.headers["Cache-Control"] = "no-store"
        res.headers["Referrer-Policy"] = "no-referrer"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.getheader.side_effect = res.headers.get
        res.read.return_value = b'{"ok":true}'
        for path, status in check.PROBES.items():
            res.status = status
            self.assertTrue(check.probe("example.invalid", path, status)["pass"])
        res.status = 200
        self.assertFalse(check.probe("example.invalid", "/api/workspace", 401)["pass"])
        res.read.return_value = b'{"ok":false}'
        self.assertFalse(check.probe("example.invalid", "/api/readyz", 200)["pass"])
        res.status = 302
        self.assertFalse(check.probe("example.invalid", "/api/readyz", 200)["pass"])
        res.status = 401
        del res.headers["Cache-Control"]
        self.assertFalse(check.probe("example.invalid", "/api/workspace", 401)["pass"])


if __name__ == "__main__":
    unittest.main()
