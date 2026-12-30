"""Loopback-only, deterministic fake model for CI."""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        try:
            for text in [
                "**Fixture** ",
                "response. ",
                "<img src=x onerror=alert(1)>",
                "\n\n```py\n",
                "print(1)",
                "\n```",
            ]:
                self.wfile.write(
                    json.dumps({"message": {"content": text}, "done": False}).encode()
                    + b"\n"
                )
                self.wfile.flush()
                time.sleep(0.25)
            self.wfile.write(b'{"message":{"content":""},"done":true,"eval_count":6}\n')
        except (BrokenPipeError, ConnectionResetError):
            return


ThreadingHTTPServer(("127.0.0.1", 11434), Model).serve_forever()
