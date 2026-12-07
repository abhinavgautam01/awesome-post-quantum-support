"""Pull a one-layer OCI fixture by digest and record TLS at the registry."""

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import secrets
import ssl
import subprocess
import tarfile
import tempfile
import time
from urllib.parse import urlsplit

from packaging_peer import GROUPS, make_cert
from probe_rpm_curl import PEER_IMAGE


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def descriptor(data, media):
    return {"mediaType": "application/vnd.oci.image." + media, "digest": digest(data), "size": len(data)}


def fixture():
    payload = secrets.token_bytes(32)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        member = tarfile.TarInfo("probe")
        member.size = len(payload)
        archive.addfile(member, io.BytesIO(payload))
    layer = gzip.compress(buf.getvalue(), mtime=0)
    diff_id = digest(buf.getvalue())
    config = json.dumps({"architecture": "arm64", "os": "linux", "config": {},
                         "rootfs": {"type": "layers", "diff_ids": [diff_id]}}).encode()
    manifest = json.dumps({"schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
                           "config": descriptor(config, "config.v1+json"),
                           "layers": [descriptor(layer, "layer.v1.tar+gzip")]}).encode()
    paths = {"/v2/": ("ping", "application/json", b"{}")}
    for route, name, media, data in (("manifests", "manifest", "manifest.v1+json", manifest),
                                     ("blobs", "config", "config.v1+json", config),
                                     ("blobs", "layer", "layer.v1.tar+gzip", layer)):
        paths["/v2/probe/image/" + route + "/" + digest(data)] = (name, descriptor(data, media)["mediaType"], data)
    return paths, {"manifest": digest(manifest), "config": digest(config), "layer": digest(layer), "diff_id": diff_id}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        item = self.server.paths.get(urlsplit(self.path).path)
        if item is None:
            self.send_error(404)
            return
        name, mime, data = item
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Docker-Content-Digest", digest(data))
        self.send_header("Docker-Distribution-API-Version", "registry/2.0")
        self.end_headers()
        print(json.dumps({"object": name, "method": self.command, "tls": self.connection.version(),
                          "group": self.connection.group(), "user_agent": self.headers.get("User-Agent")}), flush=True)
        if self.command == "GET":
            self.wfile.write(data)


def serve(root):
    paths, identities = fixture()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.set_groups(GROUPS)
    ctx.load_cert_chain(root / "ca.pem", root / "key.pem")
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as httpd:
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        httpd.paths = paths
        print(json.dumps({"digests": identities, "server": ssl.OPENSSL_VERSION, "port": httpd.server_port}), flush=True)
        httpd.serve_forever()


def docker(*args, timeout=90):
    return subprocess.check_output(["docker", *args], text=True, timeout=timeout).strip()


def probe(root):
    make_cert(root)
    scripts = Path(__file__).resolve().parent
    container = docker("run", "-d", "--network", "host",
                       "-v", f"{scripts}:/scripts:ro", "-v", f"{root}:/certs:ro",
                       PEER_IMAGE, "python", "/scripts/probe_registry_pull.py", "--serve", "/certs")
    pulled = None
    try:
        for _ in range(50):
            logs = docker("logs", container)
            if logs:
                break
            time.sleep(.1)
        if not logs:
            raise TimeoutError("Registry did not announce its loopback port")
        info = json.loads(logs.splitlines()[0])
        port = info.pop("port")
        ids = info["digests"]
        ref = f"127.0.0.1:{port}/probe/image@{ids['manifest']}"
        docker("pull", "--platform", "linux/arm64", ref)
        pulled = ref
        image = json.loads(docker("image", "inspect", ref))[0]
        deadline = time.monotonic() + 5
        required = {"manifest", "config", "layer"}
        missing = required
        while (remaining := deadline - time.monotonic()) > 0:
            logs = docker("logs", container, timeout=remaining)
            rows = [json.loads(line) for line in logs.splitlines()[1:]]
            missing = required - {r["object"] for r in rows if r["method"] == "GET"}
            if not missing:
                break
            time.sleep(.1)
        else:
            raise TimeoutError("Missing registry GETs: " + ", ".join(sorted(missing)))
        saved = root / "saved.tar"
        docker("image", "save", "-o", str(saved), ref)
        with tarfile.open(saved) as archive:
            entry, = json.load(archive.extractfile("manifest.json"))
            config_digest = digest(archive.extractfile(entry["Config"]).read())
        if (ref not in image["RepoDigests"]
                or config_digest != ids["config"] or image["RootFS"]["Layers"] != [ids["diff_id"]]):
            raise ValueError("Stored image differs from the fixture")
        return {"checked": datetime.now(timezone.utc).date().isoformat(), "engine": json.loads(docker(
            "version", "--format", "{{json .Server.Components}}")), "context": docker("context", "show"),
            "client": docker("version", "--format", "{{.Client.Version}}"), "registry_image": PEER_IMAGE,
            "registry": "loopback with a private certificate, no CA installed", "groups": GROUPS,
            **info, "requests": rows, "verified": ["manifest digest", "config digest", "layer diff ID"]}
    finally:
        try:
            if pulled:
                docker("image", "rm", pulled)
        finally:
            docker("rm", "-f", container)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", type=Path)
    args = parser.parse_args()
    if args.serve:
        serve(args.serve)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(probe(Path(tmp)), indent=2))
