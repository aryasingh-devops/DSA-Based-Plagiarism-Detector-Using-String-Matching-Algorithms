from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from detector import analyze


HOST = "127.0.0.1"
PORT = 8765
MAX_REQUEST_BYTES = 1_000_000
MAX_TEXT_LENGTH = 100_000
MAX_TOP_K = 10
ROOT = Path(__file__).resolve().parent
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}

DOCUMENTS: dict[str, dict[str, str]] = {
    "climate-and-cities": {
        "title": "Climate Change and Urban Planning",
        "text": (
            "Cities can reduce their climate impact by improving public "
            "transportation, expanding energy efficient buildings, and protecting "
            "urban green spaces. These measures lower emissions while making "
            "neighborhoods healthier and more resilient. Local governments can "
            "measure progress through air quality, energy use, and access to "
            "reliable transit."
        ),
    },
    "renewable-energy": {
        "title": "A Practical Guide to Renewable Energy",
        "text": (
            "Renewable power systems are most effective when generation, storage, "
            "and demand are planned together. Solar panels and wind turbines can "
            "reduce dependence on fossil fuels, while batteries help balance "
            "supply over time. Communities should also invest in efficient "
            "buildings and modern electricity networks."
        ),
    },
    "digital-learning": {
        "title": "Designing Better Digital Learning",
        "text": (
            "Good digital courses combine clear learning goals with frequent "
            "practice and helpful feedback. Short lessons can make complex ideas "
            "easier to revisit, while accessible design gives more learners a "
            "fair opportunity to participate. Teachers should use assessment "
            "results to adjust instruction rather than relying on a single score."
        ),
    },
}


class DetectorHandler(BaseHTTPRequestHandler):
    server_version = "StringMatchDetector/1.0"

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json({"ok": True})
            return
        if path == "/api/documents":
            self._send_json(
                [
                    {"doc_id": key, "title": value["title"]}
                    for key, value in DOCUMENTS.items()
                ]
            )
            return
        static_file = STATIC_FILES.get(path)
        if static_file:
            file_name, content_type = static_file
            try:
                content = (ROOT / "static" / file_name).read_bytes()
            except OSError:
                self._send_json({"error": f"Unable to read {file_name}."}, status=500)
                return
            self._send_bytes(content, content_type)
            return
        self._send_json({"error": "Not found."}, status=404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in {"/api/analyze", "/api/index"}:
            self._send_json({"error": "Not found."}, status=404)
            return
        try:
            payload = self._read_json()
            if path == "/api/analyze":
                self._analyze(payload)
            else:
                self._index_document(payload)
        except ValueError as error:
            self._send_json({"error": str(error)}, status=400)

    def _read_json(self) -> dict[str, Any]:
        raw_length = self.headers.get("Content-Length", "")
        try:
            length = int(raw_length)
        except ValueError as error:
            raise ValueError("A valid Content-Length header is required.") from error
        if length < 0 or length > MAX_REQUEST_BYTES:
            raise ValueError("Request body exceeds the 1 MB limit.")
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("Request body must contain valid JSON.") from error
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object.")
        return payload

    def _analyze(self, payload: dict[str, Any]) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            self._send_json({"error": "The text field must be a string."}, status=400)
            return
        if len(text) > MAX_TEXT_LENGTH:
            self._send_json(
                {"error": f"Text must be {MAX_TEXT_LENGTH:,} characters or fewer."},
                status=400,
            )
            return
        top_k = payload.get("top_k", 5)
        if not isinstance(top_k, int) or isinstance(top_k, bool):
            self._send_json({"error": "top_k must be a whole number."}, status=400)
            return
        try:
            result = analyze(text, DOCUMENTS, min(top_k, MAX_TOP_K))
        except ValueError as error:
            self._send_json({"error": str(error)}, status=400)
            return
        self._send_json(result)

    def _index_document(self, payload: dict[str, Any]) -> None:
        document_id = payload.get("doc_id")
        title = payload.get("title")
        text = payload.get("text")
        if not isinstance(document_id, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", document_id
        ):
            self._send_json(
                {
                    "error": (
                        "doc_id must be 1-64 letters, numbers, underscores, "
                        "or hyphens, and start with a letter or number."
                    )
                },
                status=400,
            )
            return
        if not isinstance(title, str) or not title.strip():
            self._send_json({"error": "A non-empty title is required."}, status=400)
            return
        if not isinstance(text, str) or not text.strip():
            self._send_json({"error": "A non-empty text field is required."}, status=400)
            return
        if len(text) > MAX_TEXT_LENGTH:
            self._send_json(
                {"error": f"Text must be {MAX_TEXT_LENGTH:,} characters or fewer."},
                status=400,
            )
            return
        DOCUMENTS[document_id] = {"title": title.strip(), "text": text}
        self._send_json({"ok": True, "doc_id": document_id}, status=201)

    def _send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status)

    def _send_bytes(
        self, body: bytes, content_type: str, status: int = 200
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string: str, *args: object) -> None:
        print(f"{self.address_string()} - {format_string % args}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), DetectorHandler)
    print(f"Plagiarism detector is running at http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping the plagiarism detector.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
