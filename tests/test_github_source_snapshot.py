import base64
import hashlib
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from app.agent.github_source_snapshot import (
    build_snapshot,
    decode_blob,
    git_blob_sha,
    save_verified_file,
    sha256_bytes,
    validate_path,
)


class Step36Tests(unittest.TestCase):

    def test_sha256(self):
        data = b"hello"
        self.assertEqual(
            sha256_bytes(data),
            hashlib.sha256(data).hexdigest()
        )

    def test_git_blob_sha(self):
        self.assertEqual(
            git_blob_sha(b"hello\n"),
            "ce013625030ba8dba906f756967f9e9ca394464a"
        )

    def test_safe_path(self):
        self.assertEqual(
            str(validate_path("app/agent/core.py")),
            "app/agent/core.py"
        )

    def test_unsafe_path(self):
        for path in (
            "../secret.py",
            "/tmp/secret.py",
            "app\\core.py",
            "app/../secret.py",
        ):
            with self.assertRaises(ValueError):
                validate_path(path)

    def test_blob_decode(self):
        data = b"print('hello')\n"

        blob = {
            "encoding": "base64",
            "content": base64.b64encode(data).decode()
        }

        self.assertEqual(decode_blob(blob), data)

    def test_verified_save(self):
        data = b"x = 1\n"
        sha = git_blob_sha(data)

        entry = {
            "path": "app/test.py",
            "sha": sha,
            "type": "blob",
            "mode": "100644",
        }

        blob = {
            "sha": sha,
            "encoding": "base64",
            "content": base64.b64encode(data).decode(),
        }

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = save_verified_file(root, entry, blob)

            self.assertEqual(result["status"], "verified")
            self.assertEqual(
                (root / "app/test.py").read_bytes(),
                data
            )
            self.assertEqual(result["line_count"], 1)

    def test_sha_mismatch_rejected(self):
        data = b"x = 1\n"

        entry = {
            "path": "app/test.py",
            "sha": "0" * 40,
            "type": "blob",
            "mode": "100644",
        }

        blob = {
            "sha": "0" * 40,
            "encoding": "base64",
            "content": base64.b64encode(data).decode(),
        }

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                save_verified_file(
                    Path(temporary),
                    entry,
                    blob
                )

    def test_partial_on_missing_blob(self):
        data = b"x = 1\n"
        sha = git_blob_sha(data)

        entries = [
            {
                "path": "app/a.py",
                "sha": sha,
                "type": "blob",
                "mode": "100644"
            },
            {
                "path": "app/b.py",
                "sha": "1" * 40,
                "type": "blob",
                "mode": "100644"
            }
        ]

        def fake_gh(endpoint):
            if endpoint.endswith(sha):
                return {
                    "sha": sha,
                    "encoding": "base64",
                    "content": base64.b64encode(data).decode()
                }

            raise RuntimeError("Mock: GitHub blob unavailable")

        with tempfile.TemporaryDirectory() as temporary:
            with patch(
                "app.agent.github_source_snapshot.collect_tree",
                return_value=("a" * 40, "b" * 40, entries)
            ):
                with patch(
                    "app.agent.github_source_snapshot.gh_json",
                    side_effect=fake_gh
                ):
                    report, manifest = build_snapshot(
                        output_root=Path(temporary)
                    )

            self.assertEqual(report["status"], "partial")
            self.assertEqual(report["verified_files"], 1)
            self.assertEqual(report["failed_files"], 1)
            self.assertTrue(manifest.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
