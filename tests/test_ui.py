import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from minilang.ui import HOST, UIHandler


@pytest.fixture(scope="module")
def port():
    with ThreadingHTTPServer((HOST, 0), UIHandler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port, method, path, body=None):
    connection = HTTPConnection(HOST, port, timeout=5)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, response.getheader("Content-Type"), response.read()
    finally:
        connection.close()


def post(port, source, optimize=True):
    status, content_type, body = request(
        port, "POST", "/api/analyze", json.dumps({"source": source, "optimize": optimize})
    )
    assert status == 200
    assert content_type == "application/json; charset=utf-8"
    return json.loads(body)


def test_home_page(port):
    status, content_type, body = request(port, "GET", "/")
    assert status == 200
    assert content_type == "text/html; charset=utf-8"
    assert b"<title>MiniLang Analyzer and Optimizer</title>" in body
    assert b'<textarea id="source"' in body


def test_examples(port, examples_dir, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    status, content_type, body = request(port, "GET", "/api/examples")
    assert status == 200
    assert content_type == "application/json; charset=utf-8"
    assert json.loads(body) == [
        {"name": path.name, "source": path.read_text(encoding="utf-8")}
        for path in sorted(examples_dir.glob("*.ml"))
    ]


def test_running_example(port, examples_dir):
    result = post(port, (examples_dir / "running.ml").read_text(encoding="utf-8"))
    assert result["ok"] is True
    assert result["equivalent"] is True
    assert result["runtime_error"] is None
    assert (result["count_before"], result["count_after"]) == (7, 1)
    assert result["tac_after"].strip() == "print 10"
    assert result["output_before"] == result["output_after"] == ["10"]
    assert result["stats"]["folding"] > 0
    assert [(item["code"], item["line"]) for item in result["diagnostics"]] == [("L6", 3)]


def test_optimize_disabled(port, examples_dir):
    result = post(port, (examples_dir / "running.ml").read_text(encoding="utf-8"), optimize=False)
    assert (result["count_before"], result["count_after"]) == (7, 7)
    assert result["tac_before"] == result["tac_after"]
    assert result["stats"] == {}
    assert result["equivalent"] is True


def test_errors_example(port, examples_dir):
    result = post(port, (examples_dir / "errors.ml").read_text(encoding="utf-8"))
    assert result["ok"] is False
    assert result["equivalent"] is None
    assert result["tac_before"] == result["tac_after"] == ""
    assert result["count_before"] == result["count_after"] == 0
    assert result["output_before"] is None and result["output_after"] is None
    assert [(item["code"], item["line"]) for item in result["diagnostics"] if item["severity"] == "error"] == [
        ("L1", 1), ("L3", 2), ("L4", 3),
    ]


def test_syntax_error(port):
    result = post(port, "print(;")
    assert result["ok"] is False
    diagnostic, = result["diagnostics"]
    assert diagnostic.keys() == {"line", "col", "severity", "code", "message"}
    assert diagnostic["code"] == "E-SYNTAX"
    assert (diagnostic["line"], diagnostic["col"], diagnostic["severity"]) == (1, 7, "error")


@pytest.mark.parametrize("body", [
    b"{",
    b"\xff",
    b'{"source": "print(1);"}',
    b'{"optimize": true}',
    b'{"source": 1, "optimize": true}',
    b'{"source": "", "optimize": 1}',
    b'{"source": "", "optimize": true, "extra": NaN}',
    b"[]",
])
def test_bad_requests(port, body):
    status, content_type, response = request(port, "POST", "/api/analyze", body)
    assert status == 400
    assert content_type == "application/json; charset=utf-8"
    assert json.loads(response)["error"]
    assert post(port, "print(1);")["output_after"] == ["1"]
