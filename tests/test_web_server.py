"""Tests for the offline web backend (F4a).

Each test starts a real HTTP server on an ephemeral loopback port and
speaks plain HTTP through http.client. No external network, no LLM.
"""

import json
import urllib.request
from http.client import HTTPConnection

import pytest

from omniresearch.web_server import chat_reply, create_server, sse_events


@pytest.fixture()
def server():
    import threading

    srv = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    host, port = srv.server_address[:2]
    yield f"http://{host}:{port}"
    srv.shutdown()
    srv.server_close()


def get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def post(base, path, payload, raw=None):
    body = raw if raw is not None else json.dumps(payload).encode("utf-8")
    conn = HTTPConnection(base.split("//", 1)[1], timeout=5)
    conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
    response = conn.getresponse()
    data = response.read()
    conn.close()
    try:
        parsed = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = data
    return response.status, parsed


def test_health_and_runs(server):
    status, health = get(server, "/api/health")
    assert status == 200
    assert health == {"status": "ok", "service": "omniresearch-web"}
    status, runs = get(server, "/api/runs")
    assert status == 200
    assert [r["id"] for r in runs["runs"]] == ["bert-journal", "agents-report", "bert-paper"]


def test_chat_post_returns_deterministic_reply(server):
    status, data = post(server, "/api/chat", {"message": "Ringkas topik X"})
    assert status == 200
    assert data["reply"] == chat_reply("Ringkas topik X")
    assert "Ringkas topik X" in data["reply"]
    status2, data2 = post(server, "/api/chat", {"message": "Ringkas topik X"})
    assert data2["reply"] == data["reply"]


def test_chat_rejects_invalid_payloads(server):
    for payload, raw in [
        (None, b"{not json"),
        ({"message": ""}, None),
        ({"message": 42}, None),
        ({"message": "a", "extra": 1}, None),
        (None, b""),
    ]:
        status, data = post(server, "/api/chat", payload, raw=raw)
        assert status == 400, (payload, raw)
        assert "error" in data


def test_chat_stream_sse_events(server):
    conn = HTTPConnection(server.split("//", 1)[1], timeout=5)
    conn.request("GET", "/api/chat/stream?message=halo")
    response = conn.getresponse()
    assert response.status == 200
    assert response.getheader("Content-Type").startswith("text/event-stream")
    body = response.read().decode("utf-8")
    conn.close()
    assert body == "".join(sse_events("halo"))
    assert "event: start" in body and "event: done" in body


def test_chat_stream_requires_message(server):
    status, data = get(server, "/api/chat/stream")
    assert status == 400
    assert "error" in data


def test_unknown_path_returns_404(server):
    status, data = get(server, "/api/nope")
    assert status == 404


def test_sse_events_are_wellformed():
    events = sse_events("pesan uji")
    assert events[0].startswith("event: start\n")
    assert events[-1] == "event: done\ndata: {}\n\n"
    import json as _json

    message_event = [e for e in events if e.startswith("event: message")][0]
    data_line = message_event.split("data: ", 1)[1].strip()
    assert _json.loads(data_line)["text"] == chat_reply("pesan uji")


def test_chat_reply_normalizes_whitespace():
    assert chat_reply("  a\n\n b  ") == chat_reply("a b")
    assert "a b" in chat_reply("  a\n\n b  ")
