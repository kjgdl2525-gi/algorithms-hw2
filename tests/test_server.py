import http.client
import re
import threading
import unittest
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import urlencode

from src.server import create_server
from src.shortener import URLShortener


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self.inputs = []
        self.links = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "form":
            self.forms.append(attributes)
        elif tag == "input":
            self.inputs.append(attributes)
        elif tag == "a":
            self.links.append(attributes)

    def handle_data(self, data):
        self.text.append(data)


def _find_collision_urls(capacity):
    buckets = [[] for _ in range(capacity)]
    for index in range(1000):
        url = f"https://example.com/collision/{index}"
        bucket = 0
        for character in url:
            bucket = (bucket * 31 + ord(character)) % capacity
        if buckets[bucket]:
            return buckets[bucket][0], url, bucket
        buckets[bucket].append(url)
    raise AssertionError("failed to find colliding URLs")


def _horner_steps(url, capacity):
    steps = []
    value = 0
    for character in url:
        next_value = (value * 31 + ord(character)) % capacity
        steps.append(
            f"Horner URL={url}, character={character!r}, "
            f"formula=({value} * 31 + {ord(character)}) % "
            f"{capacity} = {next_value}"
        )
        value = next_value
    return steps


class WebServerTests(unittest.TestCase):
    def setUp(self):
        self.shortener = URLShortener()
        self.server = create_server(
            host="127.0.0.1",
            port=0,
            shortener=self.shortener,
        )
        self.host, self.port = self.server.server_address[:2]
        self.server_thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.server_thread.start()
        self.addCleanup(self._stop_server)
        self._request("GET", "/")

    def _stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=5)
        self.assertFalse(self.server_thread.is_alive())

    def _request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=3)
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

    def _post_url(self, url):
        body = urlencode({"url": url})
        return self._request(
            "POST",
            "/shorten",
            body=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

    def _short_code_from_page(self, body):
        parser = _PageParser()
        parser.feed(body)
        links = [
            link for link in parser.links if link.get("id") == "short-url"
        ]
        self.assertEqual(len(links), 1)
        href = links[0].get("href")
        match = re.fullmatch(r"/([0-9a-zA-Z]+)", href or "")
        self.assertIsNotNone(match)
        return match.group(1), href

    def _assert_html_content_type(self, headers):
        content_type = Message()
        content_type["Content-Type"] = headers["content-type"]
        self.assertEqual(content_type.get_content_type(), "text/html")
        self.assertEqual(content_type.get_content_charset(), "utf-8")

    def _page_text(self, body):
        parser = _PageParser()
        parser.feed(body)
        return " ".join("".join(parser.text).split())

    def test_homepage_displays_url_input_form(self):
        status, headers, body = self._request("GET", "/")

        self.assertEqual(status, 200)
        self._assert_html_content_type(headers)
        parser = _PageParser()
        parser.feed(body)
        shorten_form = next(
            (form for form in parser.forms if form.get("action") == "/shorten"),
            None,
        )
        self.assertIsNotNone(shorten_form)
        self.assertEqual(shorten_form.get("method", "").lower(), "post")
        self.assertIn("url", [field.get("name") for field in parser.inputs])

    def test_post_shorten_returns_a_short_link_for_valid_url(self):
        url = "https://example.com/path?query=value#section"

        status, headers, body = self._post_url(url)

        self.assertEqual(status, 200)
        self._assert_html_content_type(headers)
        code, href = self._short_code_from_page(body)
        self.assertEqual(code, "1")
        self.assertEqual(href, f"/{code}")
        self.assertEqual(self.shortener.expand(code), url)

    def test_posting_identical_url_returns_the_same_code(self):
        url = "https://example.com/reused"

        first_status, first_headers, first_body = self._post_url(url)
        second_status, second_headers, second_body = self._post_url(url)

        self.assertEqual(first_status, 200)
        self.assertEqual(second_status, 200)
        self._assert_html_content_type(first_headers)
        self._assert_html_content_type(second_headers)
        first_code, first_href = self._short_code_from_page(first_body)
        second_code, second_href = self._short_code_from_page(second_body)
        self.assertEqual(second_code, first_code)
        self.assertEqual(second_href, first_href)

    def test_short_code_parser_ignores_table_navigation_link(self):
        body = (
            '<a href="/table">테이블</a>'
            '<a id="short-url" href="/1">/1</a>'
        )

        self.assertEqual(self._short_code_from_page(body), ("1", "/1"))

    def test_posting_invalid_url_returns_400(self):
        status, headers, body = self._post_url("ftp://example.com/file")

        self.assertEqual(status, 400)
        self._assert_html_content_type(headers)
        self.assertTrue(body.strip())

    def test_get_code_redirects_to_original_url(self):
        url = "https://example.com/redirect?x=1#part"
        code = self.shortener.shorten(url)

        status, headers, _ = self._request("GET", f"/{code}")

        self.assertEqual(status, 302)
        self.assertEqual(headers["location"], url)

    def test_invalid_code_is_400_and_unregistered_code_is_404(self):
        invalid_status, invalid_headers, _ = self._request("GET", "/a-b")
        missing_status, missing_headers, _ = self._request("GET", "/0")

        self.assertEqual(invalid_status, 400)
        self.assertEqual(missing_status, 404)
        self._assert_html_content_type(invalid_headers)
        self._assert_html_content_type(missing_headers)

    def test_unknown_path_returns_404(self):
        status, headers, _ = self._request("GET", "/unknown/path")

        self.assertEqual(status, 404)
        self._assert_html_content_type(headers)

    def test_table_displays_live_service_state_and_is_not_a_code_lookup(self):
        url = "https://example.com/table-state"
        self.shortener.shorten(url)

        status, headers, body = self._request("GET", "/table")

        self.assertEqual(status, 200)
        self._assert_html_content_type(headers)
        self.assertNotIn("location", headers)
        self.assertIn(url, self._page_text(body))

    def test_result_page_escapes_special_characters_in_url_text(self):
        url = "https://example.com/path?first=one&second=<tag>"

        status, headers, body = self._post_url(url)

        self.assertEqual(status, 200)
        self._assert_html_content_type(headers)
        self.assertEqual(self._short_code_from_page(body)[0], "1")
        self.assertIn(url, self._page_text(body))
        self.assertIn("&amp;", body)
        self.assertIn("&lt;tag&gt;", body)

    def test_table_escapes_special_characters_in_url_text(self):
        url = "https://example.com/path?first=one&second=<tag>"
        self.shortener.shorten(url)

        status, headers, body = self._request("GET", "/table")

        self.assertEqual(status, 200)
        self._assert_html_content_type(headers)
        self.assertIn(url, self._page_text(body))
        self.assertIn("&amp;", body)
        self.assertIn("&lt;tag&gt;", body)

    def test_table_displays_collision_chain_next_links_and_null_end(self):
        first_url, second_url, bucket = _find_collision_urls(capacity=8)
        first_code = self.shortener.shorten(first_url)
        second_code = self.shortener.shorten(second_url)

        status, _, body = self._request("GET", "/table")
        page_text = self._page_text(body)

        self.assertEqual(status, 200)
        self.assertIn(
            f"Bucket {bucket}: URL={second_url}, code={second_code}, "
            f"next={first_url}",
            page_text,
        )
        self.assertIn(
            f"Bucket {bucket}: URL={first_url}, code={first_code}, next=NULL",
            page_text,
        )

    def test_table_displays_each_horner_hash_intermediate(self):
        url = "https://example.com/horner"
        self.shortener.shorten(url)

        status, _, body = self._request("GET", "/table")
        page_text = self._page_text(body)

        self.assertEqual(status, 200)
        for step in _horner_steps(url, capacity=8):
            with self.subTest(step=step):
                self.assertIn(step, page_text)


if __name__ == "__main__":
    unittest.main()
