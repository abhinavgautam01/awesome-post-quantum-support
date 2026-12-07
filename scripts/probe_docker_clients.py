"""Compare the Docker CLI and Compose plugin bundled in a Docker Desktop for Mac installation."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import ssl
import subprocess
import tempfile
from threading import Thread

from packaging_peer import GROUPS, make_cert, server


def binary_info(path):
    build = subprocess.check_output(["go", "version", "-m", path], text=True)
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "go": build.splitlines()[0].split()[-1],
        "default_godebug": next((line.split("DefaultGODEBUG=", 1)[1] for line in build.splitlines()
                                 if "DefaultGODEBUG=" in line), ""),
    }


def measure(root, directory):
    resources = root / "Contents/Resources"
    cli = resources / "bin/docker"
    plugins = resources / "cli-plugins"
    compose = plugins / "docker-compose"
    with (root / "Contents/Info.plist").open("rb") as plist:
        desktop = plistlib.load(plist)["CFBundleShortVersionString"]
    (directory / "config.json").write_text(json.dumps({"cliPluginsExtraDirs": [str(plugins)]}))
    make_cert(directory)
    unrelated_ca = directory / "unrelated"
    unrelated_ca.mkdir()
    make_cert(unrelated_ca)
    info = {"checked": datetime.now(timezone.utc).date().isoformat(),
            "desktop": desktop, "architecture": platform.machine(), "server": ssl.OPENSSL_VERSION,
            "server_groups": GROUPS, "cli": binary_info(cli), "compose": binary_info(compose)}
    with server(directory) as peer:
        worker = Thread(target=peer.serve_forever, daemon=True)
        worker.start()
        env = {"HOME": str(directory), "PATH": os.defpath, "DOCKER_CONFIG": str(directory),
               "DOCKER_TLS_VERIFY": "1", "DOCKER_CERT_PATH": str(directory),
               "DOCKER_HOST": f"tcp://127.0.0.1:{peer.server_port}"}
        try:
            info["cli"]["version"] = subprocess.check_output([cli, "--version"], env=env, text=True).strip()
            info["compose"]["version"] = subprocess.check_output(
                [cli, "compose", "version", "--short"], env=env, text=True).strip()
            for name, args, override in [
                ("cli", ["container", "ls", "--format", "json"], "tlsmlkem=1"),
                ("compose", ["compose", "ls", "--all", "--format", "json"], "tlsmlkem=0"),
            ]:
                samples = []
                for setting in (None, override):
                    start = len(peer.observations)
                    child_env = env if setting is None else {**env, "GODEBUG": setting}
                    subprocess.run([cli, *args], env=child_env, check=True, capture_output=True, timeout=30)
                    groups = {group for path, group in peer.observations[start:] if path == "/containers/json"}
                    if len(groups) != 1:
                        raise RuntimeError(f"{name}: expected one group for the container list, got {groups}")
                    samples.append({"GODEBUG": setting, "group": groups.pop()})
                info[name]["container_list_requests"] = samples
                rejected = subprocess.run([cli, *args], env={**env, "DOCKER_CERT_PATH": str(unrelated_ca)},
                                          capture_output=True, text=True, timeout=30)
                if rejected.returncode == 0 or "unknown authority" not in rejected.stderr:
                    raise RuntimeError(f"{name}: expected certificate rejection, got {rejected.stderr}")
                info[name]["unrelated_ca"] = "rejected (unknown authority)"
        finally:
            peer.shutdown()
            worker.join()
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=Path("/Applications/Docker.app"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(measure(args.app.resolve(), Path(temp)), indent=2))
