"""Local browser interface for the MiniLang compiler."""

import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from . import pipeline
from .tac import format_tac


HOST = "127.0.0.1"
MAX_REQUEST_BYTES = 1024 * 1024
INDEX = Path(__file__).with_name("ui_static") / "index.html"


def analyze(source: str, optimize: bool) -> dict:
    """Compile source and return the data needed by the web interface."""
    result = pipeline.compile_source(source, optimize_code=optimize)
    return {
        "diagnostics": [
            {
                "line": diagnostic.line,
                "col": diagnostic.col,
                "severity": diagnostic.severity,
                "code": diagnostic.code,
                "message": diagnostic.message,
            }
            for diagnostic in result.diagnostics
        ],
        "tac_before": format_tac(result.tac_before),
        "tac_after": format_tac(result.tac_after),
        "count_before": len(result.tac_before),
        "count_after": len(result.tac_after),
        "stats": result.stats,
        "output_before": result.output_before,
        "output_after": result.output_after,
        "equivalent": result.equivalent,
        "runtime_error": result.runtime_error,
        "ok": result.ok,
    }


def _example_paths():
    checkout = Path(__file__).resolve().parents[2]
    if (checkout / "pyproject.toml").is_file():
        paths = sorted((checkout / "examples").glob("*.ml"))
        if paths:
            return paths

    # Wheel data files are recorded relative to the installed distribution.
    try:
        installed = distribution("minilang")
    except PackageNotFoundError:
        installed = None
    if installed is not None:
        paths = sorted(
            file.locate()
            for file in installed.files or ()
            if file.parts[-4:-1] == ("share", "minilang", "examples")
            and file.suffix == ".ml"
        )
        if paths:
            return paths

    working_dir = Path.cwd()
    for directory in (working_dir, *working_dir.parents):
        paths = sorted((directory / "examples").glob("*.ml"))
        if paths:
            return paths
    return []


def _reject_json_constant(value):
    raise ValueError(f"{value} is not a JSON value")


class UIHandler(BaseHTTPRequestHandler):
    """Serve the MiniLang page and its two JSON endpoints."""

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, data):
        self._send(status, "application/json; charset=utf-8", json.dumps(data).encode("utf-8"))

    def do_GET(self):
        path = self.path.partition("?")[0]
        try:
            if path == "/":
                index = INDEX.read_bytes()
            elif path == "/api/examples":
                examples = [
                    {"name": file.name, "source": file.read_text(encoding="utf-8")}
                    for file in _example_paths()
                ]
            else:
                self._json(404, {"error": "Page not found."})
                return
        except (OSError, UnicodeError):
            self._json(500, {"error": "Could not read the MiniLang page or examples."})
            return

        if path == "/":
            self._send(200, "text/html; charset=utf-8", index)
        else:
            self._json(200, examples)

    def do_POST(self):
        if self.path.partition("?")[0] != "/api/analyze":
            self._json(404, {"error": "Page not found."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_REQUEST_BYTES:
                raise ValueError("Invalid request length")
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete request body")
            data = json.loads(body.decode("utf-8"), parse_constant=_reject_json_constant)
        except (ValueError, RecursionError):
            self._json(400, {"error": "Expected a UTF-8 JSON body of at most 1 MiB."})
            return

        if (
            not isinstance(data, dict)
            or not isinstance(data.get("source"), str)
            or not isinstance(data.get("optimize"), bool)
        ):
            self._json(400, {"error": "Required fields are source (string) and optimize (boolean)."})
            return

        try:
            result = analyze(data["source"], data["optimize"])
        except (ValueError, RecursionError):
            self._json(400, {"error": "The source exceeds a compiler limit."})
            return
        self._json(200, result)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="minilang-ui", description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="local port (default: 8000)")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")

    try:
        with ThreadingHTTPServer((HOST, args.port), UIHandler) as server:
            url = f"http://{HOST}:{server.server_port}/"
            print(f"MiniLang UI running at {url}", flush=True)
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                print("Open the printed URL in your browser.", file=sys.stderr)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except OSError as error:
        print(f"minilang-ui: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
