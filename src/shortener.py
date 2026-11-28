"""URL validation and Base62-backed shortening."""

from urllib.parse import urlsplit

from src.base62 import decode, encode
from src.hash_table import HashTable
from src.linear_hash_table import LinearHashTable


class URLShortener:
    """Map validated URLs to sequential Base62 codes."""

    _MAX_URL_LENGTH = 8192

    def __init__(self, table_type: str = "chaining") -> None:
        if not isinstance(table_type, str):
            raise TypeError("table_type must be a string")
        if table_type not in ("chaining", "linear"):
            raise ValueError("table_type must be 'chaining' or 'linear'")

        table_class = HashTable if table_type == "chaining" else LinearHashTable
        self._table_type = table_type
        self._url_to_code = table_class()
        self._code_to_url = table_class()
        self._next_id = 1

    @classmethod
    def _validate_url(cls, url: str) -> None:
        if not isinstance(url, str):
            raise TypeError("url must be a string")
        if not url or len(url) > cls._MAX_URL_LENGTH:
            raise ValueError("url must be non-empty and at most 8192 characters")
        if any(character.isspace() for character in url):
            raise ValueError("url must not contain whitespace")

        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname
            parsed.port
        except ValueError as error:
            raise ValueError(f"invalid URL: {url!r}") from error

        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError("url must be an absolute HTTP or HTTPS URL")
        if not hostname:
            raise ValueError("url must include a hostname")

    def shorten(self, url: str) -> str:
        """Return a stable Base62 code for a valid HTTP(S) URL."""
        self._validate_url(url)

        existing_code = self._url_to_code.get(url)
        if existing_code is not None:
            return existing_code

        code = encode(self._next_id)
        self._url_to_code.put(url, code)
        self._code_to_url.put(code, url)
        self._next_id += 1
        return code

    def expand(self, code: str) -> str:
        """Return the original URL for a previously issued Base62 code."""
        decode(code)
        url = self._code_to_url.get(code)
        if url is None:
            raise KeyError(code)
        return url
