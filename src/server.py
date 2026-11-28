"""HTTP interface for the URL shortener."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

from src.hash_table import HashTable
from src.linear_hash_table import LinearHashTable
from src.shortener import URLShortener


class _ShortenerHTTPServer(HTTPServer):
    shortener: URLShortener

    def __init__(
        self,
        server_address: tuple[str, int],
        shortener: URLShortener,
    ) -> None:
        self.shortener = shortener
        super().__init__(server_address, _RequestHandler)


class _RequestHandler(BaseHTTPRequestHandler):
    server: _ShortenerHTTPServer

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            self._send_html(200, self._home_page())
            return
        if path == "/table":
            self._send_html(200, self._table_page())
            return
        if path.startswith("/") and "/" not in path[1:]:
            self._redirect(path[1:])
            return
        self._send_error_page(404, "Not found")

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/shorten":
            self._send_error_page(404, "Not found")
            return

        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type != "application/x-www-form-urlencoded":
            self._send_error_page(400, "Expected form-encoded URL data")
            return

        content_length = self.headers.get("Content-Length")
        try:
            body_length = int(content_length) if content_length is not None else -1
        except ValueError:
            body_length = -1
        if body_length < 0:
            self._send_error_page(400, "Invalid request body length")
            return

        body = self.rfile.read(body_length)
        try:
            form_data = body.decode("utf-8")
            fields = parse_qsl(
                form_data,
                keep_blank_values=True,
                strict_parsing=True,
                encoding="utf-8",
                errors="strict",
                max_num_fields=100,
            )
        except (UnicodeDecodeError, ValueError):
            self._send_error_page(400, "Invalid form data")
            return

        url = None
        for name, value in fields:
            if name == "url":
                url = value
                break
        if url is None:
            self._send_error_page(400, "Missing URL")
            return

        try:
            code = self.server.shortener.shorten(url)
        except (TypeError, ValueError) as error:
            self._send_error_page(400, str(error))
            return

        safe_code = escape(code, quote=True)
        safe_url = escape(url, quote=True)
        page = (
            "<!doctype html><html lang=\"ko\"><meta charset=\"utf-8\">"
            "<title>단축 결과</title><body>"
            f"<p>단축 링크: <a id=\"short-url\" href=\"/{safe_code}\">"
            f"/{safe_code}</a></p>"
            f"<p>원본 URL: {safe_url}</p>"
            '<p><a href="/table">테이블 상태</a></p>'
            "</body></html>"
        )
        self._send_html(200, page)

    def _redirect(self, code: str) -> None:
        try:
            url = self.server.shortener.expand(code)
        except ValueError as error:
            self._send_error_page(400, str(error))
            return
        except KeyError:
            self._send_error_page(404, "Short code not found")
            return

        self.send_response(302)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _home_page(self) -> str:
        return (
            "<!doctype html><html lang=\"ko\"><meta charset=\"utf-8\">"
            "<title>URL 단축기</title><body>"
            "<h1>URL 단축기</h1>"
            '<form action="/shorten" method="post">'
            '<label for="url">URL</label>'
            '<input id="url" name="url" type="text" required>'
            '<button type="submit">단축</button>'
            "</form>"
            '<p><a href="/table">테이블 상태</a></p>'
            "</body></html>"
        )

    def _table_page(self) -> str:
        table = self.server.shortener._url_to_code
        lines = ["URL → code 해시 테이블"]
        if isinstance(table, LinearHashTable):
            lines[0] += " (linear)"
            self._append_linear_table(lines, table)
        else:
            self._append_chained_table(lines, table)

        table_contents = "\n".join(escape(line) for line in lines)
        return (
            "<!doctype html><html lang=\"ko\"><meta charset=\"utf-8\">"
            "<title>테이블 상태</title><body>"
            "<h1>실제 URL → code 테이블</h1>"
            f"<pre>{table_contents}</pre>"
            '<p><a href="/">돌아가기</a></p>'
            "</body></html>"
        )

    def _append_chained_table(self, lines: list[str], table: HashTable) -> None:
        for bucket_index, first_node in enumerate(table._buckets):
            node = first_node
            if node is None:
                lines.append(f"Bucket {bucket_index}: NULL")
                continue

            while node is not None:
                next_url = node.next.key if node.next is not None else "NULL"
                lines.append(
                    f"Bucket {bucket_index}: URL={node.key}, "
                    f"code={node.value}, next={next_url}"
                )
                value = 0
                for character in node.key:
                    next_value = (
                        value * 31 + ord(character)
                    ) % table.capacity
                    lines.append(
                        f"Horner URL={node.key}, character={character!r}, "
                        f"formula=({value} * 31 + {ord(character)}) % "
                        f"{table.capacity} = {next_value}"
                    )
                    value = next_value
                node = node.next

    def _append_linear_table(
        self,
        lines: list[str],
        table: LinearHashTable,
    ) -> None:
        for slot_index, entry in enumerate(table._slots):
            if entry is None:
                lines.append(f"Slot {slot_index}: EMPTY")
                continue
            lines.append(
                f"Slot {slot_index}: URL={entry.key}, code={entry.value}"
            )

        for entry in table._slots:
            if entry is None:
                continue
            if table.get(entry.key) != entry.value:
                raise RuntimeError("stored URL could not be found in its table")
            probe_count = table.last_probe_count
            start = table._initial_slot(entry.key)
            for offset in range(probe_count):
                slot_index = (start + offset) % table.capacity
                probed_entry = table._slots[slot_index]
                if probed_entry is None:
                    raise RuntimeError(
                        "stored URL lookup encountered an empty slot"
                    )
                if probed_entry.key == entry.key:
                    result = "match"
                else:
                    result = f"collision URL={probed_entry.key}"
                lines.append(
                    f"Probe URL={entry.key}, slot={slot_index}, result={result}"
                )

            value = 0
            for character in entry.key:
                next_value = (value * 31 + ord(character)) % table.capacity
                lines.append(
                    f"Horner URL={entry.key}, character={character!r}, "
                    f"formula=({value} * 31 + {ord(character)}) % "
                    f"{table.capacity} = {next_value}"
                )
                value = next_value

    def _send_error_page(self, status: int, message: str) -> None:
        page = (
            "<!doctype html><html lang=\"ko\"><meta charset=\"utf-8\">"
            "<title>요청 오류</title><body>"
            f"<h1>{status}</h1><p>{escape(message, quote=True)}</p>"
            '<p><a href="/">돌아가기</a></p>'
            "</body></html>"
        )
        self._send_html(status, page)

    def _send_html(self, status: int, page: str) -> None:
        response_body = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    shortener: URLShortener | None = None,
) -> HTTPServer:
    """Create an HTTP server without starting its request loop."""
    service = shortener if shortener is not None else URLShortener()
    return _ShortenerHTTPServer((host, port), service)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the URL shortener server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--table-type",
        choices=("chaining", "linear"),
        default="chaining",
    )
    arguments = parser.parse_args()

    server = create_server(
        host=arguments.host,
        port=arguments.port,
        shortener=URLShortener(table_type=arguments.table_type),
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
