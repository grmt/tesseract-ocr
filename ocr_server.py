#!/usr/bin/env python3
"""Minimal HTTP wrapper around the tesseract CLI binary.

POST an image (raw bytes -- PNG/JPEG/TIFF, anything leptonica reads) to
/ocr and get back {"text": "..."}. Deliberately stdlib-only and calls
tesseract as a plain subprocess per request rather than embedding a
model-serving framework: this container exists purely to isolate one
lightweight OCR engine (a ~5MB binary + ~22MB language data, no
persistent model loaded in memory) as its own portable service, kept
separate from the WordPress runtime so it stays easy to move to a new
host independently of everything else.
"""
import glob
import json
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = 8080
# Default language. POST /ocr?lang=fra, or lang=fra+deu for a receipt in
# both, picks other installed models; GET /health lists them.
LANG = "nld"
TESSDATA = "/usr/share/tessdata"
LANG_PATTERN = re.compile(r"^[a-z]{3}(?:_[a-z]+)?(?:\+[a-z]{3}(?:_[a-z]+)?)*$")


def installed_languages():
    return sorted(
        os.path.basename(f)[: -len(".traineddata")]
        for f in glob.glob(os.path.join(TESSDATA, "*.traineddata"))
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlparse(self.path).path == "/health":
            self._send_json({"ok": True, "languages": installed_languages()})
            return
        self._send_json({"error": "not found"}, status=404)

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/ocr":
            self._send_json({"error": "not found"}, status=404)
            return
        # A query string reads "+" as a space, so "lang=fra+deu" arrives as
        # "fra deu"; both spellings (and %2B) mean the same.
        lang = parse_qs(url.query).get("lang", [LANG])[0].strip().replace(" ", "+")
        missing = [l for l in lang.split("+") if l not in installed_languages()]
        if not LANG_PATTERN.match(lang) or missing:
            self._send_json(
                {"error": f"unknown language: {lang}", "languages": installed_languages()},
                status=400,
            )
            return

        length = int(self.headers.get("Content-Length", 0))
        image_bytes = self.rfile.read(length)
        print(f"[ocr] received {len(image_bytes)} bytes (Content-Length header: {length})", flush=True)
        if not image_bytes:
            self._send_json({"error": "empty body"}, status=400)
            return

        try:
            result = subprocess.run(
                ["tesseract", "-", "-", "-l", lang],
                input=image_bytes,
                capture_output=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            self._send_json({"error": "OCR timed out"}, status=504)
            return
        except FileNotFoundError:
            self._send_json({"error": "tesseract binary not found"}, status=500)
            return

        if result.returncode != 0:
            err = result.stderr.decode("utf-8", "replace")
            print(f"[tesseract exit {result.returncode}] {err}", flush=True)
            self._send_json({"error": err}, status=500)
            return

        self._send_json({"text": result.stdout.decode("utf-8", "replace")})


if __name__ == "__main__":
    print(f"Tesseract OCR service listening on :{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
