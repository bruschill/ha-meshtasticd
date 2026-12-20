"""Test-only Supervisor endpoint on the isolated Docker test network."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Discovery(BaseHTTPRequestHandler):
    attempts = 0
    # A stale record is present on every simulated Supervisor startup.
    port = 9999

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        valid = (
            self.path == "/discovery"
            and self.headers.get("Authorization") == "Bearer fixture"
            and self.headers.get_content_type() == "application/json"
            and body == {"service": "meshtastic", "config": {"port": 4403}}
        )
        if valid:
            Discovery.attempts += 1
        if valid and Discovery.attempts == 1:
            print("test redirect", flush=True)
            self.send_response(307)
            self.send_header("Location", "/unexpected")
            self.end_headers()
            return
        if valid and Discovery.attempts == 2:
            print("test error envelope", flush=True)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"result":"error","message":"not ready"}')
            return
        if valid:
            if Discovery.port != body["config"]["port"]:
                Discovery.port = body["config"]["port"]
                print("replaced stale record", flush=True)
            print("valid announcement", flush=True)
        self.send_response(200 if valid else 400)
        self.end_headers()
        self.wfile.write(b'{"result":"ok","data":{"uuid":"fixture"}}')


HTTPServer(("0.0.0.0", 80), Discovery).serve_forever()
