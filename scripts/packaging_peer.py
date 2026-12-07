"""TLS 1.3 loopback peer for the distribution and Docker client probes (Python 3.15+)."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import ssl
import subprocess
import sys
from urllib.parse import urlsplit

GROUPS = "X25519MLKEM768:X25519"
GIT_REF = "1234567890abcdef1234567890abcdef12345678"


def make_cert(directory):
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
        "-subj", "/CN=packaging probe", "-addext", "subjectAltName=IP:127.0.0.1,DNS:localhost",
        "-addext", "basicConstraints=critical,CA:TRUE",
        "-keyout", str(directory / "key.pem"), "-out", str(directory / "ca.pem"),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.respond()

    def do_GET(self):
        self.respond()

    def respond(self):
        path = re.sub(r"^/v\d+\.\d+/", "/", urlsplit(self.path).path)
        group = self.connection.group()
        bodies = {"/_ping": b"OK", "/containers/json": b"[]", "/group": group.encode(),
                  "/fixture.git/info/refs": f"{GIT_REF}\trefs/heads/main\n".encode(),
                  "/fixture.git/HEAD": b"ref: refs/heads/main\n"}
        if path not in bodies:
            self.send_error(404)
            return
        self.server.observations.append((path, group))
        self.send_response(200)
        self.send_header("X-Probe-Group", group)
        self.send_header("API-Version", "1.52")
        self.send_header("Content-Type", "application/json" if path == "/containers/json" else "text/plain")
        self.send_header("Content-Length", str(len(bodies[path])))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(bodies[path])


def server(directory, groups=GROUPS, certificate="ca.pem"):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    if groups is not None:
        context.set_groups(groups)
    context.load_cert_chain(directory / certificate, directory / "key.pem")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    httpd.socket = context.wrap_socket(httpd.socket, server_side=True)
    httpd.observations = []
    return httpd


if __name__ == "__main__":
    with server(Path(sys.argv[1])) as peer:
        print(json.dumps({"port": peer.server_port, "openssl": ssl.OPENSSL_VERSION}), flush=True)
        peer.serve_forever()
