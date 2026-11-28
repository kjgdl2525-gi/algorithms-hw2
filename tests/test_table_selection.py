import http.client
import sys
import threading
import unittest
from contextlib import contextmanager
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import urlencode

from src.hash_table import HashTable
from src.linear_hash_table import LinearHashTable
from src.server import create_server
from src.shortener import URLShortener


TABLE_TYPES = ("chaining", "linear")


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text = []
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "a":
            self.links.append(dict(attrs))

    def handle_data(self, data):
        self.text.append(data)


def _find_urls_for_bucket(capacity, bucket, count):
    urls = []
    for index in range(10000):
        url = f"https://example.com/collision/{index}"
        value = 0
        for character in url:
            value = (value * 31 + ord(character)) % capacity
        if value == bucket:
            urls.append(url)
            if len(urls) == count:
                return urls
    raise AssertionError("failed to find enough URLs for the requested bucket")


def _horner_lines(url, capacity):
    lines = []
    value = 0
    for character in url:
        next_value = (value * 31 + ord(character)) % capacity
        lines.append(
            f"Horner URL={url}, character={character!r}, "
            f"formula=({value} * 31 + {ord(character)}) % "
            f"{capacity} = {next_value}"
        )
        value = next_value
    return lines


@contextmanager
def _running_server(shortener):
    server = create_server(
        host="127.0.0.1",
        port=0,
        shortener=shortener,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(server, method, path, body=None, headers=None):
    host, port = server.server_address[:2]
    connection = http.client.HTTPConnection(host, port, timeout=3)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        response_body = response.read().decode("utf-8")
        response_headers = {
            name.lower(): value for name, value in response.getheaders()
        }
        return response.status, response_headers, response_body
    finally:
        connection.close()


def _post_url(server, url):
    return _request(
        server,
        "POST",
        "/shorten",
        body=urlencode({"url": url}),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )


def _page_text(body):
    parser = _PageParser()
    parser.feed(body)
    return parser, " ".join("".join(parser.text).split())


class URLShortenerTableSelectionTests(unittest.TestCase):
    def test_chaining_remains_the_default(self):
        shortener = URLShortener()

        self.assertIsInstance(shortener._url_to_code, HashTable)
        self.assertIsInstance(shortener._code_to_url, HashTable)

    def test_both_table_types_support_shortening_and_base62_boundaries(self):
        for table_type, table_class in (
            ("chaining", HashTable),
            ("linear", LinearHashTable),
        ):
            with self.subTest(table_type=table_type):
                shortener = URLShortener(table_type=table_type)
                self.assertIsInstance(shortener._url_to_code, table_class)
                self.assertIsInstance(shortener._code_to_url, table_class)

                url = "https://example.com/reused"
                code = shortener.shorten(url)
                self.assertEqual(code, "1")
                self.assertEqual(shortener.shorten(url), code)
                self.assertEqual(
                    shortener.shorten("https://example.com/next"),
                    "2",
                )
                self.assertEqual(shortener.expand(code), url)

                boundary_shortener = URLShortener(table_type=table_type)
                codes = [
                    boundary_shortener.shorten(
                        f"https://example.com/boundary/{index}"
                    )
                    for index in range(1, 63)
                ]
                self.assertEqual(codes[60], "Z")
                self.assertEqual(codes[61], "10")

    def test_both_table_types_have_the_same_input_error_behavior(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = URLShortener(table_type=table_type)
                with self.assertRaises(TypeError):
                    shortener.shorten(None)
                with self.assertRaises(ValueError):
                    shortener.shorten("ftp://example.com/file")
                with self.assertRaises(TypeError):
                    shortener.expand(None)
                with self.assertRaises(ValueError):
                    shortener.expand("")
                with self.assertRaises(KeyError):
                    shortener.expand("0")

    def test_table_type_rejects_invalid_values(self):
        with self.assertRaises(TypeError):
            URLShortener(table_type=None)
        with self.assertRaises(ValueError):
            URLShortener(table_type="unknown")

    @patch("src.server.create_server")
    @patch("src.server.URLShortener")
    def test_server_cli_selects_the_requested_table_type(
        self,
        shortener_factory,
        server_factory,
    ):
        fake_shortener = shortener_factory.return_value
        fake_server = server_factory.return_value
        with patch.object(
            sys,
            "argv",
            ["server", "--table-type", "linear"],
        ):
            from src.server import main

            main()

        shortener_factory.assert_called_once_with(table_type="linear")
        server_factory.assert_called_once_with(
            host="0.0.0.0",
            port=8000,
            shortener=fake_shortener,
        )
        fake_server.serve_forever.assert_called_once_with()
        fake_server.server_close.assert_called_once_with()


class WebServerTableSelectionTests(unittest.TestCase):
    def test_existing_web_behavior_is_preserved_for_both_table_types(self):
        url = "https://example.com/web-flow?item=1"
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = URLShortener(table_type=table_type)
                with _running_server(shortener) as server:
                    first_status, _, first_body = _post_url(server, url)
                    second_status, _, second_body = _post_url(server, url)
                    self.assertEqual(first_status, 200)
                    self.assertEqual(second_status, 200)

                    first_page, _ = _page_text(first_body)
                    second_page, _ = _page_text(second_body)
                    short_links = [
                        link
                        for link in first_page.links
                        if link.get("id") == "short-url"
                    ]
                    repeated_links = [
                        link
                        for link in second_page.links
                        if link.get("id") == "short-url"
                    ]
                    self.assertEqual(len(short_links), 1)
                    self.assertEqual(len(repeated_links), 1)
                    href = short_links[0]["href"]
                    self.assertEqual(repeated_links[0]["href"], href)

                    redirect_status, headers, _ = _request(
                        server,
                        "GET",
                        href,
                    )
                    self.assertEqual(redirect_status, 302)
                    self.assertEqual(headers["location"], url)

                    invalid_status, _, _ = _post_url(
                        server,
                        "ftp://example.com/file",
                    )
                    malformed_status, _, _ = _request(
                        server,
                        "GET",
                        "/a-b",
                    )
                    missing_status, _, _ = _request(
                        server,
                        "GET",
                        "/0",
                    )
                    self.assertEqual(invalid_status, 400)
                    self.assertEqual(malformed_status, 400)
                    self.assertEqual(missing_status, 404)

    def test_linear_table_shows_slots_empty_entries_and_wrapped_probe_path(self):
        shortener = URLShortener(table_type="linear")
        capacity = shortener._url_to_code.capacity
        first_url, second_url = _find_urls_for_bucket(
            capacity,
            capacity - 1,
            2,
        )
        first_code = shortener.shorten(first_url)
        second_code = shortener.shorten(second_url)

        with _running_server(shortener) as server:
            status, _, body = _request(server, "GET", "/table")

        _, page_text = _page_text(body)
        self.assertEqual(status, 200)
        self.assertIn(
            f"Slot {capacity - 1}: URL={first_url}, code={first_code}",
            page_text,
        )
        self.assertIn(
            f"Slot 0: URL={second_url}, code={second_code}",
            page_text,
        )
        self.assertIn("Slot 1: EMPTY", page_text)
        self.assertIn(
            f"Probe URL={second_url}, slot={capacity - 1}, "
            f"result=collision URL={first_url}",
            page_text,
        )
        self.assertIn(
            f"Probe URL={second_url}, slot=0, result=match",
            page_text,
        )
        for line in _horner_lines(second_url, capacity):
            with self.subTest(line=line):
                self.assertIn(line, page_text)

    def test_linear_backend_escapes_urls_on_result_and_table_pages(self):
        shortener = URLShortener(table_type="linear")
        url = "https://example.com/path?first=one&second=<tag>"

        with _running_server(shortener) as server:
            result_status, _, result_body = _post_url(server, url)
            table_status, _, table_body = _request(server, "GET", "/table")

        result_parser, result_text = _page_text(result_body)
        table_parser, table_text = _page_text(table_body)
        self.assertEqual(result_status, 200)
        self.assertEqual(table_status, 200)
        self.assertIn(url, result_text)
        self.assertIn(url, table_text)
        self.assertIn("&amp;", result_body)
        self.assertIn("&lt;tag&gt;", result_body)
        self.assertIn("&amp;", table_body)
        self.assertIn("&lt;tag&gt;", table_body)
        self.assertNotIn("tag", result_parser.tags)
        self.assertNotIn("tag", table_parser.tags)


if __name__ == "__main__":
    unittest.main()
