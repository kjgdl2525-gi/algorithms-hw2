import unittest

from src.shortener import URLShortener


class URLShortenerTests(unittest.TestCase):
    def setUp(self):
        self.shortener = URLShortener()

    def test_shorten_and_expand_http_and_https_urls(self):
        urls = (
            "http://example.com/path?query=value#section",
            "https://example.com/other",
        )

        for url in urls:
            with self.subTest(url=url):
                code = self.shortener.shorten(url)
                self.assertEqual(self.shortener.expand(code), url)

    def test_identical_url_reuses_code_without_skipping_next_id(self):
        url = "https://example.com/path"

        first_code = self.shortener.shorten(url)
        repeated_code = self.shortener.shorten(url)
        next_code = self.shortener.shorten("https://example.com/another")

        self.assertEqual(first_code, "1")
        self.assertEqual(repeated_code, first_code)
        self.assertEqual(next_code, "2")

    def test_distinct_url_strings_receive_distinct_codes(self):
        first = self.shortener.shorten("https://example.com")
        second = self.shortener.shorten("https://example.com/")

        self.assertNotEqual(first, second)

    def test_sequential_ids_use_base62_at_boundary(self):
        codes = [
            self.shortener.shorten(f"https://example.com/{index}")
            for index in range(1, 63)
        ]

        self.assertEqual(codes[60], "Z")
        self.assertEqual(codes[61], "10")

    def test_invalid_urls_raise_value_error(self):
        invalid_urls = (
            "",
            "   ",
            "/relative/path",
            "ftp://example.com/file",
            "http:///missing-host",
            "https://example.com:invalid/",
            "https://example.com/has space",
        )

        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.shortener.shorten(url)

    def test_non_string_url_raises_type_error(self):
        with self.assertRaises(TypeError):
            self.shortener.shorten(None)

    def test_url_length_limit_includes_8192_and_rejects_8193(self):
        prefix = "https://x/"
        accepted = prefix + "a" * (8192 - len(prefix))
        rejected = prefix + "a" * (8193 - len(prefix))

        code = self.shortener.shorten(accepted)
        self.assertEqual(self.shortener.expand(code), accepted)
        with self.assertRaises(ValueError):
            self.shortener.shorten(rejected)

    def test_missing_but_valid_codes_raise_key_error(self):
        for code in ("0", "a"):
            with self.subTest(code=code):
                with self.assertRaises(KeyError):
                    self.shortener.expand(code)

    def test_malformed_codes_raise_value_error(self):
        for code in ("", "a-b", "é"):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    self.shortener.expand(code)

    def test_non_string_code_raises_type_error(self):
        with self.assertRaises(TypeError):
            self.shortener.expand(None)

    def test_invalid_url_does_not_consume_id(self):
        first = self.shortener.shorten("https://example.com/first")

        with self.assertRaises(ValueError):
            self.shortener.shorten("ftp://example.com/invalid")

        second = self.shortener.shorten("https://example.com/second")

        self.assertEqual(first, "1")
        self.assertEqual(second, "2")
        self.assertEqual(
            self.shortener.expand(first),
            "https://example.com/first",
        )
if __name__ == "__main__":
    unittest.main()
