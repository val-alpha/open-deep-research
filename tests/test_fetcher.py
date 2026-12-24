from io import BytesIO

import pytest
from pypdf import PdfWriter

from omniresearch.adapters import AdapterError
from omniresearch.export import export_pdf
from omniresearch.fetcher import fetch_fulltext, fetch_fulltext_tool


class FakeResponse:
    def __init__(self, data, content_type="text/plain", status=200):
        self.data = data
        self.status = status
        self.headers = {"Content-Type": content_type}

    def read(self, size=-1):
        return self.data if size < 0 else self.data[:size]

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False


def allow_target(url):
    return None


def test_fetch_local_text_file(tmp_path):
    path = tmp_path / "source.txt"
    path.write_text("Hello local", encoding="utf-8")

    assert fetch_fulltext(path, input_root=tmp_path) == "Hello local"


def test_fetch_rejects_local_path_outside_input_root(tmp_path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("secret", encoding="utf-8")

    with pytest.raises(ValueError, match="input root"):
        fetch_fulltext(secret, input_root=allowed)


def test_fetch_html_url_extracts_text():
    html = b"<html><head><style>hidden</style></head><body><h1>Title</h1><p>Hello <b>world</b></p><script>bad()</script></body></html>"

    def opener(request, timeout):
        return FakeResponse(html, "text/html")

    text = fetch_fulltext(
        "https://example.org/page",
        opener=opener,
        target_validator=allow_target,
    )

    assert "Title" in text
    assert "Hello" in text
    assert "world" in text
    assert "hidden" not in text
    assert "bad()" not in text
    assert "<h1>" not in text


def test_fetch_pdf_url_extracts_text(tmp_path):
    path = tmp_path / "source.pdf"
    export_pdf("Hello fulltext", path)
    data = path.read_bytes()

    def opener(request, timeout):
        return FakeResponse(data, "application/pdf")

    text = fetch_fulltext(
        "https://example.org/paper.pdf",
        opener=opener,
        target_validator=allow_target,
    )

    assert "Hello fulltext" in text


def test_fetch_encrypted_pdf_has_structured_error():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.encrypt("secret")
    buffer = BytesIO()
    writer.write(buffer)

    def opener(request, timeout):
        return FakeResponse(buffer.getvalue(), "application/pdf")

    with pytest.raises(ValueError, match="encrypted PDF"):
        fetch_fulltext(
            "https://example.org/encrypted.pdf",
            opener=opener,
            target_validator=allow_target,
        )


def test_fetch_rejects_oversized_response():
    def opener(request, timeout):
        return FakeResponse(b"123456")

    with pytest.raises(AdapterError, match="exceeds"):
        fetch_fulltext(
            "https://example.org/large",
            max_bytes=3,
            opener=opener,
            target_validator=allow_target,
        )


def test_fetch_uses_opener_director_open(monkeypatch):
    class FakeOpenerDirector:
        def open(self, request, timeout):
            return FakeResponse(b"Hello", "text/plain")

    monkeypatch.setattr("omniresearch.fetcher.build_opener", lambda handler: FakeOpenerDirector())

    text = fetch_fulltext("https://example.org/", target_validator=allow_target)

    assert text == "Hello"


def test_fetch_rejects_invalid_port():
    with pytest.raises(AdapterError, match="invalid URL target"):
        fetch_fulltext("http://example.com:99999/")


def test_fetch_blocks_loopback_and_link_local_targets():
    def opener(request, timeout):
        raise AssertionError("network opener must not be called")

    with pytest.raises(AdapterError, match="not allowed"):
        fetch_fulltext("http://127.0.0.1/", opener=opener)
    with pytest.raises(AdapterError, match="not allowed"):
        fetch_fulltext("http://169.254.169.254/latest/meta-data", opener=opener)


def test_mcp_fetch_rejects_client_numeric_bounds():
    with pytest.raises(TypeError):
        fetch_fulltext_tool("https://example.org", max_bytes=10**15)
