"""Measure packaged Git and Cargo in the disposable Debian transports image."""

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
from threading import Thread
from urllib.parse import urlsplit

from packaging_peer import GROUPS, make_cert

HYBRID = "X25519MLKEM768"
CRATE = "tls-probe-dep"


def run(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_fixture(root):
    repo = root / "dep.git"
    run("git", "init", "-q", "-b", "main", str(repo))
    (repo / "Cargo.toml").write_text(f'[package]\nname="{CRATE}"\nversion="0.1.0"\nedition="2021"\n')
    (repo / "src").mkdir()
    (repo / "src/lib.rs").write_text("pub const VALUE: u8 = 1;\n")
    run("git", "-C", repo, "add", "Cargo.toml", "src")
    run("git", "-C", repo, "-c", "user.name=probe", "-c", "user.email=probe@localhost",
        "commit", "-qm", "fixture", env={**os.environ, "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
                                        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z"})
    archive = root / "dep.crate"
    with tarfile.open(archive, "w:gz") as tar:
        for name in ("Cargo.toml", "src/lib.rs"):
            tar.add(repo / name, arcname=f"{CRATE}-0.1.0/{name}")
    index = {"name": CRATE, "vers": "0.1.0", "deps": [], "features": {}, "cksum": sha256(archive)}
    return archive.read_bytes(), json.dumps(index).encode() + b"\n"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.serve()

    def do_POST(self):
        self.serve()

    def serve(self):
        path = urlsplit(self.path)
        if path.path in ("/dep.git/info/refs", "/dep.git/git-upload-pack"):
            env = {**os.environ, "GIT_PROJECT_ROOT": str(self.server.root), "GIT_HTTP_EXPORT_ALL": "1",
                   "REQUEST_METHOD": self.command, "PATH_INFO": path.path, "QUERY_STRING": path.query,
                   "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                   "CONTENT_LENGTH": self.headers.get("Content-Length", "0")}
            output = subprocess.check_output(["git", "http-backend"], env=env,
                                             input=self.rfile.read(int(env["CONTENT_LENGTH"])))
            headers, body = output.split(b"\r\n\r\n", 1)
            fields = dict(line.decode().split(": ", 1) for line in headers.split(b"\r\n"))
            status = int(fields.get("Status", "200").split()[0])
            mime = fields.get("Content-Type", "text/plain")
        elif path.path in self.server.bodies:
            status, mime, body = 200, "application/octet-stream", self.server.bodies[path.path]
        else:
            self.send_error(404)
            return
        self.server.requests.append({"path": path.path, "status": status,
                                     "tls": self.connection.version(), "group": self.connection.group()})
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Peer(ThreadingHTTPServer):
    def __init__(self, root, fixture, groups, minimum):
        super().__init__(("127.0.0.1", 0), Handler)
        self.root = root
        self.url = f"https://localhost:{self.server_port}"
        self.bodies = {}
        if fixture is not None:
            archive, index = fixture
            self.bodies = {"/index/config.json": json.dumps({"dl": self.url + "/{crate}-{version}.crate"}).encode(),
                           "/index/tl/s-/tls-probe-dep": index, f"/{CRATE}-0.1.0.crate": archive}
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = minimum
        self.context.set_groups(groups)
        self.context.load_cert_chain(root / "ca.pem", root / "key.pem")
        self.requests = []
        self.errors = []
        self.worker = Thread(target=self.serve_forever, daemon=True)
        self.worker.start()

    def get_request(self):
        sock, address = super().get_request()
        try:
            return self.context.wrap_socket(sock, server_side=True), address
        except ssl.SSLError as exc:
            self.errors.append(exc.reason)
            sock.close()
            raise

    def __exit__(self, *args):
        self.shutdown()
        self.worker.join()
        super().__exit__(*args)


def measure(peer, args, **kwargs):
    peer.requests.clear()
    peer.errors.clear()
    proc = subprocess.run(args, capture_output=True, text=True, timeout=90, **kwargs)
    result = {"exit": proc.returncode, "requests": list(peer.requests), "tls_errors": list(peer.errors)}
    if proc.returncode:
        if not peer.errors:
            raise RuntimeError(proc.stderr)
        result["client_error"] = proc.stderr.strip().replace(peer.url, "LOCAL_PEER")
    return proc, result


def versions():
    lines = run("dpkg-query", "-W", "-f=${db:Status-Abbrev} ${binary:Package} ${Version}\\n")
    return dict(line[4:].split() for line in lines.splitlines() if line.startswith("ii "))


def libcurl_package(helper):
    for line in run("ldd", helper).splitlines():
        fields = line.split()
        if fields and fields[0].startswith("libcurl") and fields[1] == "=>":
            library = Path(fields[2]).resolve()
            return {"library": str(library), "owner": run("dpkg-query", "-S", library),
                    "sha256": sha256(library)}
    raise RuntimeError("Git HTTPS helper has no dynamic libcurl dependency")


def git_trial(peer, expected):
    proc, result = measure(peer, ["git", "ls-remote", peer.url + "/dep.git", "refs/heads/main"])
    if not proc.returncode and (proc.stdout.strip() != expected or not peer.requests):
        raise RuntimeError("Git did not read the expected ref from the peer")
    return result


def cargo_trial(peer, cargo, rustc, mode, root):
    root.mkdir()
    (root / "src").mkdir()
    (root / "src/lib.rs").touch()
    config = root / ".cargo"
    config.mkdir()
    (config / "config.toml").write_text('[source.crates-io]\nreplace-with="probe"\n[source.probe]\n'
                                        f'registry="sparse+{peer.url}/index/"\n')
    dep = '"=0.1.0"' if mode == "registry" else '{git="' + peer.url + '/dep.git"}'
    (root / "Cargo.toml").write_text('[package]\nname="caller"\nversion="0.1.0"\nedition="2021"\n'
                                     f'[dependencies]\n{CRATE}={dep}\n')
    env = {**os.environ, "CARGO_HOME": str(root / "cache"), "RUSTC": rustc,
           "CARGO_NET_RETRY": "0", "CARGO_NET_GIT_FETCH_WITH_CLI": str(mode == "git-cli").lower()}
    proc, result = measure(peer, [cargo, "fetch"], env=env, cwd=root)
    if proc.returncode == 0:
        paths = {r["path"] for r in result["requests"] if r["status"] == 200}
        required = set(peer.bodies) if mode == "registry" else {"/dep.git/info/refs", "/dep.git/git-upload-pack"}
        metadata = json.loads(run(cargo, "metadata", "--locked", "--offline", "--format-version", "1",
                                  cwd=root, env=env))
        if not required <= paths or not any(p["name"] == CRATE for p in metadata["packages"]):
            raise RuntimeError(f"Incomplete {mode} fetch: {paths}")
    return result


def experiment(root):
    make_cert(root)
    fixture = make_fixture(root)
    ref = run("git", "-C", root / "dep.git", "rev-parse", "HEAD")
    expected = f"{ref}\trefs/heads/main"
    shutil.copy(root / "ca.pem", "/usr/local/share/ca-certificates/pq-fixture.crt")
    run("update-ca-certificates")
    before = versions()
    result = {"checked": datetime.now(timezone.utc).date().isoformat(),
              "debian": Path("/etc/debian_version").read_text().strip(), "arch": run("dpkg", "--print-architecture"),
              "peer": ssl.OPENSSL_VERSION, "mixed_groups": GROUPS, "hybrid_only": HYBRID, "git_ref": ref,
              "stable_packages": {p: v for p, v in before.items() if p.split(":")[0] in
                                  {"git", "cargo", "curl", "libgit2-1.9", "libgnutls30t64", "libssl3t64",
                                   "libcurl3t64-gnutls", "libcurl4t64", "libmbedtls21"}}, "cargo": {}}
    helper = Path(run("git", "--exec-path")) / "git-remote-https"
    git_files = [Path("/usr/bin/git"), helper]
    hashes = {str(p): sha256(p) for p in git_files}
    result["git_sha256"] = hashes
    with Peer(root, fixture, GROUPS, ssl.TLSVersion.TLSv1_3) as mixed, \
         Peer(root, fixture, HYBRID, ssl.TLSVersion.TLSv1_3) as hybrid, \
         Peer(root, fixture, GROUPS, ssl.TLSVersion.TLSv1_2) as cargo_peer:
        proc, result["hybrid_peer_control"] = measure(hybrid, ["curl", "-q", "-fsS",
                hybrid.url + "/dep.git/info/refs?service=git-upload-pack"])
        if proc.returncode or ref not in proc.stdout or not hybrid.requests:
            raise RuntimeError("Hybrid-only peer failed its curl control")
        result["stable_git"] = {"mixed": git_trial(mixed, expected), "hybrid_only": git_trial(hybrid, expected)}
        result["stable_git"]["libcurl"] = libcurl_package(helper)
        matched = run("/usr/bin/cargo", "--version").split()[1]
        for name, version in (("debian", None), ("rustup-matched", matched), ("rustup-image", None)):
            if name == "debian":
                cargo, rustc = "/usr/bin/cargo", "/usr/bin/rustc"
            else:
                cmd = ["rustup", "which"] + (["--toolchain", version] if version else [])
                cargo, rustc = run(*cmd, "cargo"), run(*cmd, "rustc")
            row = {"build": run(cargo, "-Vv"), "sha256": sha256(Path(cargo))}
            for mode in ("registry", "git-built-in", "git-cli"):
                print(f"Fetching {name} {mode}", file=sys.stderr)
                row[mode] = cargo_trial(cargo_peer, cargo, rustc, mode, root / f"{name}-{mode}")
            result["cargo"][name] = row
        sources = Path("/etc/apt/sources.list.d/probe-backports.list")
        sources.write_text("deb https://deb.debian.org/debian trixie-backports main\n")
        run("apt-get", "update")
        result["apt_policy_before"] = run("apt-cache", "policy", "libcurl3t64-gnutls")
        run("apt-get", "-y", "--no-install-recommends", "install", "libcurl3t64-gnutls/trixie-backports")
        after = versions()
        result["package_changes"] = {p: [before.get(p), after.get(p)] for p in sorted(before.keys() | after.keys())
                                     if before.get(p) != after.get(p)}
        if not any(p.startswith("libcurl3t64-gnutls:") for p in result["package_changes"]) or any(
                sha256(p) != hashes[str(p)] for p in git_files):
            raise RuntimeError("Expected a package change with identical Git binaries")
        result["backports_git"] = {"mixed": git_trial(mixed, expected), "hybrid_only": git_trial(hybrid, expected)}
        result["backports_git"]["libcurl"] = libcurl_package(helper)
    return result


if __name__ == "__main__":
    if os.getenv("PQ_DEBIAN_TRANSPORTS_IMAGE") != "1":
        sys.exit("Run inside the disposable debian-transports.Dockerfile image.")
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(experiment(Path(directory)), indent=2))
