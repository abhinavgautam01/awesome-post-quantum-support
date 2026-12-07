"""Compare a Deno release's native fetch and node:tls against the same HTTPS peer."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import ssl
import subprocess
import tempfile
from threading import Thread
import zipfile

from packaging_peer import GROUPS, make_cert, server

FETCH = """
const r = await fetch(Deno.args[0]);
if (!r.ok) throw Error(String(r.status));
console.log(await r.text());
"""
NODE_TLS = """
import { connect } from "node:tls";
const url = new URL(Deno.args[0]);
const socket = connect({host: url.hostname, port: Number(url.port),
                        ca: Deno.readTextFileSync(Deno.args[1])});
socket.once("secureConnect", () => socket.write(
  "GET /group HTTP/1.0\\r\\nHost: " + url.host + "\\r\\nConnection: close\\r\\n\\r\\n"));
let response = "";
for await (const chunk of socket) response += chunk.toString();
if (!response.startsWith("HTTP/1.0 200 ")) throw Error(response);
console.log(response.split("\\r\\n\\r\\n")[1]);
"""


def probe(deno, root):
    ca = root / "authority"
    ca.mkdir()
    make_cert(ca)
    other = root / "unrelated"
    other.mkdir()
    make_cert(other)
    ext = root / "leaf.ext"
    ext.write_text("basicConstraints=critical,CA:FALSE\nsubjectAltName=IP:127.0.0.1,DNS:localhost\n"
                   "extendedKeyUsage=serverAuth\nkeyUsage=digitalSignature,keyEncipherment\n")
    for args in (["req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost",
                  "-keyout", "key.pem", "-out", "request.pem"],
                 ["x509", "-req", "-in", "request.pem", "-CA", ca / "ca.pem", "-CAkey", ca / "key.pem",
                  "-set_serial", "2", "-days", "1", "-extfile", ext, "-out", "leaf.pem"]):
        subprocess.run(["openssl", *args], cwd=root, check=True, capture_output=True)
    with deno.open("rb") as executable:
        digest = hashlib.file_digest(executable, "sha256").hexdigest()
    result = {"checked": datetime.now(timezone.utc).date().isoformat(), "platform": platform.platform(),
              "binary_sha256": digest,
              "version": subprocess.check_output([deno, "--version"], text=True).strip(),
              "server": ssl.OPENSSL_VERSION, "runs": []}
    for policy in (None, GROUPS, "X25519", "X25519MLKEM768"):
        with server(root, policy, "leaf.pem") as peer:
            retries = []
            def trace(sock, direction, version, content_type, message, data):
                # RFC 8446 encodes HelloRetryRequest as ServerHello with a fixed random.
                if direction == "write" and content_type == 22 and message == 2:
                    if data[6:38] == hashlib.sha256(b"HelloRetryRequest").digest():
                        retries.append(True)
            peer.socket.context._msg_callback = trace
            worker = Thread(target=peer.serve_forever, daemon=True)
            worker.start()
            try:
                url = f"https://127.0.0.1:{peer.server_port}/group"
                for api, code in (("fetch", FETCH), ("node:tls", NODE_TLS)):
                    for authority in ([ca, other] if policy == GROUPS else [ca]):
                        cert = authority / "ca.pem"
                        env = {**os.environ, "DENO_DIR": str(root / "cache"), "DENO_NO_UPDATE_CHECK": "1",
                               "DENO_CERT": str(cert), "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
                        peer.observations.clear()
                        retries.clear()
                        proc = subprocess.run([deno, "eval", code, url, str(cert)], env=env,
                                              capture_output=True, timeout=20, text=True)
                        group = proc.stdout.strip()
                        if authority == ca:
                            if proc.returncode or peer.observations != [("/group", group)]:
                                raise RuntimeError(f"{api}: {proc.stderr} {peer.observations}")
                        elif not proc.returncode or peer.observations or not any(
                                token in proc.stderr.lower() for token in ("issuer", "certificate", "cert_")):
                            raise RuntimeError(f"{api}: expected rejection of unrelated CA: {proc.stderr}")
                        result["runs"].append({"api": api, "server_groups": policy or "OpenSSL default",
                                               "trusted_ca": authority == ca, "exit": proc.returncode,
                                               "hello_retry_requests": len(retries),
                                               "selected_group": group if authority == ca else None})
            finally:
                peer.shutdown()
                worker.join()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deno", type=Path)
    parser.add_argument("--archive", type=Path, help="verify the macOS release ZIP against the executable")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        result = probe(args.deno.resolve(), Path(directory))
        if args.archive:
            with zipfile.ZipFile(args.archive) as bundle, bundle.open("deno") as member:
                if hashlib.file_digest(member, "sha256").hexdigest() != result["binary_sha256"]:
                    raise ValueError("Deno executable differs from release ZIP")
            with args.archive.open("rb") as archive:
                result["archive_sha256"] = hashlib.file_digest(archive, "sha256").hexdigest()
        print(json.dumps(result, indent=2))
