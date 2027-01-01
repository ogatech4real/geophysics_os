import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_credentials import redact, finding_paths, REDACTED


def fake_token(role):
    header = base64.urlsafe_b64encode(b'{"alg":"HS256"}').rstrip(b"=")
    payload = base64.urlsafe_b64encode(json.dumps({"role": role}).encode()).rstrip(b"=")
    return b".".join((header, payload, b"x" * 43))


class CredentialTests(unittest.TestCase):
    def test_redaction_preserves_public_and_non_token_text(self):
        private, public = fake_token("service_role"), fake_token("anon")
        modern = b"sb_secret_" + b"x" * 40
        original = b"prefix " + private + b" " + modern + b" " + public + b"\r\n"
        expected = b"prefix " + REDACTED + b" " + REDACTED + b" " + public + b"\r\n"
        self.assertEqual(redact(original), expected)
        self.assertEqual(redact(expected), expected)
        self.assertEqual(redact(b"sb_secret_example"), b"sb_secret_example")

    def test_paths_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "good.md").write_bytes(b"placeholder")
            (root / "bad.md").write_bytes(fake_token("service_role"))
            self.assertEqual(finding_paths(root, ["good.md", "bad.md"]), ["bad.md"])

    def test_missing_path_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                finding_paths(Path(directory), ["absent"])
