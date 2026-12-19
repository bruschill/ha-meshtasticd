"""Test-only Supervisor endpoint on the isolated Docker test network."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Discovery(BaseHTTPRequestHandler):
    redirect_once = True

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        valid = (
            self.path == "/discovery"
            and self.headers.get("Authorization") == "Bearer fixture"
            and self.headers.get_content_type() == "application/json"
            and body == {"service": "meshtastic", "config": {"port": 4403}}
        )
        if valid and Discovery.redirect_once:
            Discovery.redirect_once = False
            print("test redirect", flush=True)
            self.send_response(307)
            self.send_header("Location", "/unexpected")
            self.end_headers()
            return
        if valid:
            print("valid announcement", flush=True)
        self.send_response(200 if valid else 400)
        self.end_headers()
        self.wfile.write(b'{"result":"ok","data":{"uuid":"fixture"}}')


HTTPServer(("0.0.0.0", 80), Discovery).serve_forever()
