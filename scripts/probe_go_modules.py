"""Fetch a tagged Go module over a loopback module proxy and the system Git client."""

from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import ssl
import tempfile
import zipfile

from packaging_peer import make_cert, GROUPS
from probe_debian_transports import Peer, measure, run, sha256, libcurl_package, versions

MODULE = "fixture.test/dep.git"
VERSION = "v0.1.0"


def fixture(root):
    repo = root / "dep.git"
    run("git", "init", "-q", "-b", "main", repo)
    files = {"go.mod": f"module {MODULE}\n\ngo 1.22\n", "probe.go": "package probe\n"}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, content in files.items():
            (repo / name).write_text(content)
            archive.writestr(f"{MODULE}@{VERSION}/{name}", content)
    run("git", "-C", repo, "add", "go.mod", "probe.go")
    date = "2000-01-01T00:00:00Z"
    run("git", "-C", repo, "-c", "user.name=probe", "-c", "user.email=probe@localhost", "commit",
        "-qm", "fixture", env={**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    run("git", "-C", repo, "tag", VERSION)
    prefix = f"/{MODULE}/@v/{VERSION}"
    return {prefix + ".zip": buf.getvalue(), prefix + ".mod": files["go.mod"].encode(),
            prefix + ".info": json.dumps({"Version": VERSION, "Time": date}).encode()}


def experiment(root):
    make_cert(root)
    responses = fixture(root)
    helper = Path(run("git", "--exec-path")) / "git-remote-https"
    results = {"checked": datetime.now(timezone.utc).date().isoformat(),
               "debian": Path("/etc/debian_version").read_text().strip(),
               "go": run("go", "version"), "git": run("git", "--version"),
               "git_https_sha256": sha256(helper), "git_libcurl": libcurl_package(helper),
               "module": MODULE, "tag": VERSION, "commit": run("git", "-C", root / "dep.git", "rev-parse", VERSION),
               "server": ssl.OPENSSL_VERSION, "groups": GROUPS, "runs": {}}
    packages = versions()
    results["packages"] = {p: v for p, v in packages.items()
                           if p in ("git", "golang-go") or p.startswith(("golang-1.", "libcurl3t64-gnutls:"))}
    results["GOSUMDB"] = "off"
    with Peer(root, None, GROUPS, ssl.TLSVersion.TLSv1_3) as peer:
        peer.bodies.update(responses)
        for name, private in (("proxy", ""), ("direct", MODULE), ("private-via-proxy", MODULE)):
            work = root / name
            work.mkdir()
            (work / "go.mod").write_text("module example.test/caller\n\ngo 1.22\n")
            config = work / ".gitconfig"
            for url in ("https://fixture.test/dep", "https://fixture.test/dep.git"):
                run("git", "config", "--file", config, "--add", f"url.{peer.url}/dep.git.insteadOf", url)
            env = {"PATH": os.defpath, "HOME": str(work), "GOPATH": str(work / "gopath"), "GOENV": "off",
                   "GOTOOLCHAIN": "local", "GOSUMDB": "off", "GOPROXY": peer.url, "GOPRIVATE": private,
                   "SSL_CERT_FILE": str(root / "ca.pem"), "GIT_SSL_CAINFO": str(root / "ca.pem")}
            if name == "private-via-proxy":
                env["GONOPROXY"] = "none"
            proc, record = measure(peer, ["go", "mod", "download", "-json", MODULE + "@" + VERSION], env=env, cwd=work)
            if proc.returncode:
                raise RuntimeError(proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            paths = {r["path"] for r in record["requests"]}
            expected = set(responses) if name != "direct" else {"/dep.git/info/refs", "/dep.git/git-upload-pack"}
            if paths != expected or data["Version"] != VERSION:
                raise ValueError(f"Unexpected {name} download: {paths}")
            results["runs"][name] = {**record, "GOPRIVATE": private, "GONOPROXY": env.get("GONOPROXY"),
                                     "sum": data["Sum"], "go_mod_sum": data["GoModSum"]}
    for key in ("sum", "go_mod_sum"):
        if len({record[key] for record in results["runs"].values()}) != 1:
            raise ValueError(f"The downloads differ in {key}")
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(experiment(Path(tmp)), indent=2))
