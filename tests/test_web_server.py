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


def make_manifest(root, run_id, artifacts=None, stages=None):
    import json as _json

    run_dir = root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"run_id": run_id, "artifacts": artifacts or [], "stages": stages or {}}
    (run_dir / "run_manifest.json").write_text(_json.dumps(manifest), encoding="utf-8")
    return run_dir


def test_runs_from_manifests(tmp_path):
    from omniresearch.web_runs import list_runs
    from omniresearch.web_server import create_server

    make_manifest(tmp_path, "run-alpha", artifacts=[{"path": "a.txt"}], stages={"S1": {}})
    make_manifest(tmp_path, "run-betta", stages={"S1": {}, "S2": {}})
    (tmp_path / "not-a-run").mkdir()
    (tmp_path / "bad manifest!").mkdir()
    broken = tmp_path / "run-broken"
    broken.mkdir()
    (broken / "run_manifest.json").write_text("{not json", encoding="utf-8")
    mismatch = tmp_path / "run-mismatch"
    mismatch.mkdir()
    (mismatch / "run_manifest.json").write_text(
        json.dumps({"run_id": "other", "artifacts": [], "stages": {}}), encoding="utf-8"
    )

    runs = list_runs(tmp_path)
    assert [r["id"] for r in runs] == ["run-alpha", "run-betta"]
    assert runs[0]["artifacts"] == 1
    assert runs[0]["stages"] == ["S1"]
    assert runs[1]["stages"] == ["S1", "S2"]
    assert runs[0]["status"] == "running"
    assert runs[0]["title"] == "run-alpha"

    srv = create_server("127.0.0.1", 0, runs_dir=str(tmp_path))
    import threading

    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = srv.server_address[:2]
        status, data = get(f"http://{host}:{port}", "/api/runs")
        assert status == 200
        assert data["source"] == "manifests"
        assert [r["id"] for r in data["runs"]] == ["run-alpha", "run-betta"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_runs_missing_directory_returns_empty(tmp_path):
    from omniresearch.web_runs import list_runs

    assert list_runs(tmp_path / "missing") == []


def test_runs_demo_source_without_runs_dir(server):
    status, data = get(server, "/api/runs")
    assert status == 200
    assert data["source"] == "demo"
    assert [r["id"] for r in data["runs"]] == ["bert-journal", "agents-report", "bert-paper"]


def test_run_detail_endpoint(tmp_path):
    from omniresearch.web_server import create_server

    run_dir = tmp_path / "demo-1"
    run_dir.mkdir()
    manifest = {
        "run_id": "demo-1",
        "artifacts": [{"path": "report.md", "kind": "text", "produced_by_stage": "S10", "size": 7}],
        "stages": {"S1": {"status": "done"}},
    }
    (run_dir / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    spec_dir = run_dir / "spec"
    spec_dir.mkdir()
    (spec_dir / "research_spec.json").write_text(json.dumps({"topic": "Uji detail", "mode": "report"}), encoding="utf-8")
    audit_dir = run_dir / "audit"
    audit_dir.mkdir()
    (audit_dir / "gates.json").write_text(
        json.dumps({"citation": {"passed": True, "failures": []}, "quality": {"passed": False, "failures": ["below"]}}),
        encoding="utf-8",
    )

    srv = create_server("127.0.0.1", 0, runs_dir=str(tmp_path))
    import threading

    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = srv.server_address[:2]
        base = f"http://{host}:{port}"
        status, data = get(base, "/api/runs/demo-1")
        assert status == 200
        assert data["title"] == "Uji detail"
        assert data["status"] == "running"
        assert data["artifacts"][0]["path"] == "report.md"
        status, detail = get(base, "/api/runs/demo-1/detail")
        assert status == 200
        assert detail["gates"]["citation"]["passed"] is True
        assert detail["gates"]["quality"]["failures"] == ["below"]
        assert "gates" not in {k: v for k, v in detail.items() if k == "artifacts"}
        status, _ = get(base, "/api/runs/missing-run/detail")
        assert status == 404
        status, _ = get(base, "/api/runs/missing-run")
        assert status == 404
        status, _ = get(base, "/api/runs/..%2Fescape")
        assert status == 404
    finally:
        srv.shutdown()
        srv.server_close()


def test_run_graph_endpoint(tmp_path):
    import threading

    from omniresearch.web_server import create_server

    run_dir = tmp_path / "demo-graph"
    run_dir.mkdir()
    (run_dir / "run_manifest.json").write_text(
        json.dumps({"run_id": "demo-graph", "artifacts": [], "stages": {"S15": {"status": "done"}}}), encoding="utf-8"
    )
    spec_dir = run_dir / "spec"
    spec_dir.mkdir()
    spec = {
        "topic": "Uji graph",
        "mode": "journal",
        "sections": [
            {"id": "intro", "title": "Introduction", "depends_on": []},
            {"id": "method", "title": "Method", "depends_on": ["intro"]},
        ],
    }
    (spec_dir / "research_spec.json").write_text(json.dumps(spec), encoding="utf-8")
    lit_dir = run_dir / "literature"
    lit_dir.mkdir()
    sources = [{"title": "Sumber A", "verified": True}, {"title": "Sumber B", "verified": False}, "not-a-dict"]
    (lit_dir / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
    audit_dir = run_dir / "audit"
    audit_dir.mkdir()
    gates = {
        "citation": {"passed": True, "failures": []},
        "quality": {"passed": False, "failures": ["below"]},
        "broken": {"passed": "not-a-bool"},
    }
    (audit_dir / "gates.json").write_text(json.dumps(gates), encoding="utf-8")

    srv = create_server("127.0.0.1", 0, runs_dir=str(tmp_path))
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = srv.server_address[:2]
        base = f"http://{host}:{port}"
        status, graph = get(base, "/api/runs/demo-graph/graph")
        assert status == 200
        assert graph["title"] == "Uji graph"
        kinds = {node["kind"] for node in graph["nodes"]}
        assert kinds == {"topic", "section", "source", "gate"}
        node_ids = {node["id"] for node in graph["nodes"]}
        assert node_ids == {
            "topic", "section:intro", "section:method", "source:0", "source:1", "gate:citation", "gate:quality",
        }
        nodes_by_id = {node["id"]: node for node in graph["nodes"]}
        assert nodes_by_id["gate:citation"]["passed"] is True
        assert nodes_by_id["gate:quality"]["passed"] is False
        edge_pairs = {(edge["from"], edge["to"]) for edge in graph["edges"]}
        assert ("section:intro", "section:method") in edge_pairs
        assert ("source:0", "topic") in edge_pairs
        assert ("source:1", "topic") in edge_pairs
        assert ("topic", "gate:citation") in edge_pairs
        assert ("topic", "gate:quality") in edge_pairs
        assert graph["counts"]["sections"] == 2
        assert graph["counts"]["sources"] == 2
        assert graph["counts"]["gates"] == 2
        assert graph["counts"]["gates_passed"] == 1
        assert graph["counts"]["edges"] == 6
        failure_edges = [edge for edge in graph["edges"] if edge.get("kind") == "failure"]
        assert failure_edges == [{"from": "gate:quality", "to": "topic", "kind": "failure"}]
        assert graph["truncated"] is False

        status, _ = get(base, "/api/runs/missing-run/graph")
        assert status == 404
        status, _ = get(base, "/api/runs/demo-graph/graph/extra")
        assert status == 404
    finally:
        srv.shutdown()
        srv.server_close()


def test_run_graph_endpoint_minimal_run(tmp_path):
    import threading

    from omniresearch.web_server import create_server

    run_dir = tmp_path / "demo-min"
    run_dir.mkdir()
    (run_dir / "run_manifest.json").write_text(
        json.dumps({"run_id": "demo-min", "artifacts": [], "stages": {}}), encoding="utf-8"
    )

    srv = create_server("127.0.0.1", 0, runs_dir=str(tmp_path))
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = srv.server_address[:2]
        base = f"http://{host}:{port}"
        status, graph = get(base, "/api/runs/demo-min/graph")
        assert status == 200
        assert [node["id"] for node in graph["nodes"]] == ["topic"]
        assert graph["edges"] == []
        assert graph["counts"]["sections"] == 0
        assert graph["counts"]["sources"] == 0
        assert graph["truncated"] is False
    finally:
        srv.shutdown()
        srv.server_close()


def test_run_figure_endpoint(tmp_path):
    import threading

    from omniresearch.web_server import create_server

    run_dir = tmp_path / "demo-fig"
    figures = run_dir / "figures"
    figures.mkdir(parents=True)
    (run_dir / "run_manifest.json").write_text(
        json.dumps({"run_id": "demo-fig", "artifacts": [], "stages": {}}), encoding="utf-8"
    )
    (figures / "figure.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'></svg>", encoding="utf-8")
    (figures / "figure.json").write_text('{"caption": "Uji figure"}', encoding="utf-8")
    (figures / "figure.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (figures / "table.csv").write_text("index,value\r\n1,1\r\n2,2\r\n", encoding="utf-8")
    (figures / "table.json").write_text('{"caption": "Uji tabel"}', encoding="utf-8")
    (figures / "table.md").write_text("| index | value |\n| --- | --- |\n| 1 | 1 |\n", encoding="utf-8")

    srv = create_server("127.0.0.1", 0, runs_dir=str(tmp_path))
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = srv.server_address[:2]
        base = f"http://{host}:{port}"

        status, data = get(base, "/api/runs/demo-fig/figure/json")
        assert status == 200
        assert data["caption"] == "Uji figure"

        import urllib.request

        with urllib.request.urlopen(base + "/api/runs/demo-fig/figure/svg", timeout=5) as response:
            assert response.status == 200
            assert response.getheader("Content-Type") == "image/svg+xml"
            assert b"<svg" in response.read()

        conn = HTTPConnection(f"{host}:{port}", timeout=5)
        conn.request("GET", "/api/runs/demo-fig/figure/png")
        response = conn.getresponse()
        body = response.read()
        conn.close()
        assert response.status == 200
        assert response.getheader("Content-Type") == "image/png"
        assert body.startswith(b"\x89PNG")

        status, data = get(base, "/api/runs/demo-fig/figure/table-json")
        assert status == 200
        assert data["caption"] == "Uji tabel"

        conn = HTTPConnection(f"{host}:{port}", timeout=5)
        conn.request("GET", "/api/runs/demo-fig/figure/table-csv")
        response = conn.getresponse()
        body = response.read()
        conn.close()
        assert response.status == 200
        assert response.getheader("Content-Type") == "text/csv; charset=utf-8"
        assert body.startswith(b"index,value")

        import urllib.request as _urllib

        with _urllib.urlopen(base + "/api/runs/demo-fig/figure/table-md", timeout=5) as response:
            assert response.status == 200
            assert response.getheader("Content-Type") == "text/markdown; charset=utf-8"
            assert b"| index | value |" in response.read()

        status, _ = get(base, "/api/runs/demo-fig/figure/txt")
        assert status == 404
        status, _ = get(base, "/api/runs/missing/figure/svg")
        assert status == 404
        status, _ = get(base, "/api/runs/demo-fig/figure/svg/extra")
        assert status == 404

        manifest_dir = tmp_path / "no-figures"
        manifest_dir.mkdir()
        (manifest_dir / "run_manifest.json").write_text(
            json.dumps({"run_id": "no-figures", "artifacts": [], "stages": {}}), encoding="utf-8"
        )
        status, _ = get(base, "/api/runs/no-figures/figure/svg")
        assert status == 404
    finally:
        srv.shutdown()
        srv.server_close()


def test_web_main_rejects_non_loopback_host():
    from omniresearch.web_server import main

    with pytest.raises(SystemExit) as excinfo:
        main(["--host", "0.0.0.0"])
    assert excinfo.value.code == 2


def test_web_main_rejects_out_of_range_port():
    from omniresearch.web_server import main

    with pytest.raises(SystemExit) as excinfo:
        main(["--port", "0"])
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit) as excinfo:
        main(["--port", "70000"])
    assert excinfo.value.code == 2


def test_web_main_rejects_missing_runs_dir(tmp_path):
    from omniresearch.web_server import main

    with pytest.raises(SystemExit) as excinfo:
        main(["--runs-dir", str(tmp_path / "missing")])
    assert excinfo.value.code == 2


def test_web_main_rejects_non_integer_port():
    from omniresearch.web_server import main

    with pytest.raises(SystemExit):
        main(["--port", "not-a-port"])
