import unittest

from app.agent.source_segmenter import (
    digest,
    split_source,
)


class Step37Tests(unittest.TestCase):

    def test_reconstruct_function(self):
        source = (
            b"def calculate(x):\n"
            b"    y = x + 1\n"
            b"    return y\n"
        )

        segments = split_source(source)

        self.assertEqual(
            b"".join(s["content"] for s in segments),
            source
        )

        self.assertGreaterEqual(
            len(segments), 2
        )

    def test_comments_preserved(self):
        source = (
            b"# first comment\n"
            b"\n"
            b"def a():\n"
            b"    # inside comment\n"
            b"    return 1\n"
            b"\n"
            b"# last comment\n"
        )

        segments = split_source(source)

        self.assertEqual(
            b"".join(s["content"] for s in segments),
            source
        )

    def test_crlf_preserved(self):
        source = (
            b"def a():\r\n"
            b"    return 1\r\n"
        )

        segments = split_source(source)

        self.assertEqual(
            b"".join(s["content"] for s in segments),
            source
        )

    def test_unicode_preserved(self):
        source = (
            "def message():\n"
            "    return '안녕하세요'\n"
        ).encode("utf-8")

        segments = split_source(source)

        self.assertEqual(
            b"".join(s["content"] for s in segments),
            source
        )

    def test_empty_file(self):
        self.assertEqual(
            split_source(b""),
            []
        )

    def test_syntax_error_rejected(self):
        with self.assertRaises(SyntaxError):
            split_source(
                b"def broken(:\n"
            )

    def test_oversized_not_truncated(self):
        source = (
            "def big():\n" +
            "".join(
                f"    x{i} = {i}\n"
                for i in range(60)
            )
        ).encode()

        segments = split_source(source)

        self.assertEqual(
            b"".join(s["content"] for s in segments),
            source
        )

    def test_hash_stable(self):
        data = b"original"
        self.assertEqual(
            digest(data),
            digest(bytes(data))
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
