"""Compare stock Git HTTPS and curl in disposable Alpine and Arch containers."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile

from packaging_peer import GIT_REF, GROUPS, make_cert
from probe_rpm_curl import PEER_IMAGE, docker, peer_info

CLIENTS = r"""
set -eu
. /etc/os-release
case "$ID" in
    alpine)
        apk add --no-cache --upgrade git curl >&2
        apk info -v | grep -E '^(git|curl|libcurl|libssl3)-[0-9]' | sort > /tmp/builds
        ;;
    arch)
        pacman-key --init >&2
        if ! pacman -Syu --needed --noconfirm git curl >/tmp/pacman.log 2>&1; then
            cat /tmp/pacman.log >&2
            grep -q 'error restricting syscalls via seccomp' /tmp/pacman.log
            pacman -Syu --disable-sandbox-syscalls --needed --noconfirm git curl >&2
        fi
        pacman -Q git curl openssl > /tmp/builds
        ;;
    *) echo "Unsupported distribution: $ID" >&2; exit 1 ;;
esac
url="https://127.0.0.1:$1/fixture.git"
if git ls-remote "$url" refs/heads/main > /dev/null 2>/tmp/git-untrusted; then
    echo "Git accepted the untrusted peer" >&2
    exit 1
fi
grep -Eiq 'certificate (problem|verif)|self.signed' /tmp/git-untrusted
status=0
curl -q --silent --output /dev/null "$url/info/refs" || status=$?
test "$status" -eq 60
expected=$(printf '%s\trefs/heads/main' "$2")
GIT_SSL_CAINFO=/ca.pem GIT_TRACE_CURL=1 git ls-remote "$url" refs/heads/main > /tmp/ref 2>/tmp/git-trace || {
    cat /tmp/git-trace >&2
    exit 1
}
test "$(cat /tmp/ref)" = "$expected"
curl -q --cacert /ca.pem --fail --silent --show-error -D /tmp/headers "$url/info/refs" > /tmp/ref
test "$(cat /tmp/ref)" = "$expected"
git -c http.sslBackend=probe ls-remote "$url" 2>/tmp/backends && exit 1
grep -q 'Supported SSL backends:' /tmp/backends
test -s /tmp/builds
echo "distribution=$PRETTY_NAME"
echo "untrusted_ca=both clients rejected the peer"
echo "packages=$(paste -sd ',' /tmp/builds)"
echo "curl_version=$(curl -q -V | head -1)"
echo "git_backends=$(sed -n '/Supported SSL backends:/{n;p;}' /tmp/backends | tr -d '[:space:]')"
echo "git_group=$(awk 'tolower($0) ~ /recv header: x-probe-group:/ {print $NF}' /tmp/git-trace | tr -d '\r' | sort -u)"
echo "curl_group=$(awk 'tolower($1) == "x-probe-group:" {print $2}' /tmp/headers | tr -d '\r')"
"""


def measure(images, platform, directory):
    make_cert(directory)
    source = Path(__file__).with_name("packaging_peer.py").resolve()
    peer = docker("run", "--detach", "--volume", f"{source}:/peer.py:ro",
                  "--volume", f"{directory}:/certs:ro", PEER_IMAGE, "python", "/peer.py", "/certs")
    try:
        info = peer_info(peer)
        rows = []
        for image in images:
            subprocess.run(["docker", "pull", "--platform", platform, image], check=True,
                           stdout=subprocess.DEVNULL)
            digest = docker("image", "inspect", "--format", "{{index .RepoDigests 0}}", image)
            output = subprocess.check_output([
                "docker", "run", "--rm", "--platform", platform, "--network", f"container:{peer}",
                "--volume", f"{directory}/ca.pem:/ca.pem:ro", digest,
                "sh", "-c", CLIENTS, "probe", str(info["port"]), GIT_REF,
            ], text=True)
            row = dict(line.split("=", 1) for line in output.strip().splitlines())
            row["packages"] = row["packages"].split(",")
            if not row["git_backends"]:
                raise ValueError(f"{image}: missing Git TLS backend")
            for key in ("git_group", "curl_group"):
                if row[key].lower() not in GROUPS.lower().split(":"):
                    raise ValueError(f"{image}: unexpected peer group for {key}: {row[key]!r}")
            rows.append({"image": digest, **row})
        return {"checked": datetime.now(timezone.utc).date().isoformat(), "platform": platform,
                "peer_image": PEER_IMAGE, "server": info["openssl"], "server_groups": GROUPS,
                "reference": GIT_REF, "clients": rows}
    finally:
        docker("rm", "--force", peer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", default="linux/amd64")
    parser.add_argument("images", nargs="*", default=["alpine:latest", "archlinux:base"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(measure(args.images, args.platform, Path(temp)), indent=2))
