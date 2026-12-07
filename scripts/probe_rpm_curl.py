"""Measure packaged curl against one TLS peer in an isolated Docker network namespace."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import time

from packaging_peer import GROUPS, make_cert

PEER_IMAGE = "python@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e"
CURL_PROBE = r"""
set -eu
url="https://127.0.0.1:$1/group"
policy=/etc/crypto-policies/back-ends/opensslcnf.config
request() {
    curl -q --silent --show-error --fail --max-time 10 --noproxy '*' --cacert /ca.pem "$url"
}
. /etc/os-release
echo "distribution=$PRETTY_NAME"
rpm -qf /usr/bin/curl | sed 's/^/package=/'
curl -q --version | head -1 | sed 's/^/version=/'
rpm -q openssl-libs | sed 's/^/openssl_rpm=/'
rpm -q crypto-policies | sed 's/^/policy_rpm=/'
sed 's/^/active_policy=/' /etc/crypto-policies/state/current
grep '^Groups *=' "$policy" | sed 's/^/policy_groups=/'
test "$(grep -c '^Groups *=' "$policy")" -eq 1
stock=$(request)
echo "stock=$stock"
status=0
curl -q --silent --fail --max-time 10 --noproxy '*' --cacert /unrelated.pem "$url" >/dev/null || status=$?
test "$status" -eq 60
echo "unrelated_ca_curl_exit=$status"
for group in X25519 X25519MLKEM768; do
    sed -i "s/^Groups *=.*/Groups = $group/" "$(readlink -f "$policy")"
    selected=$(request)
    echo "$group=$selected"
done
"""


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=120).strip()


def peer_info(container):
    for _ in range(100):
        status = docker("inspect", "--format", "{{.State.Status}}", container)
        if status != "running":
            raise RuntimeError(docker("logs", container) or f"TLS peer {status}")
        output = docker("logs", container)
        if output:
            return json.loads(output)
        time.sleep(0.1)
    raise TimeoutError("TLS peer did not start")


def measure(images, platform, directory):
    make_cert(directory)
    unrelated_ca = directory / "unrelated"
    unrelated_ca.mkdir()
    make_cert(unrelated_ca)
    source = Path(__file__).with_name("packaging_peer.py").resolve()
    container = docker("run", "--detach", "--platform", platform, "--network", "none",
                       "--volume", f"{source}:/peer.py:ro", "--volume", f"{directory}:/certs:ro",
                       PEER_IMAGE, "python", "/peer.py", "/certs")
    try:
        peer = peer_info(container)
        rows = []
        for image in images:
            output = docker("run", "--rm", "--platform", platform, "--network", f"container:{container}",
                            "--volume", f"{directory}/ca.pem:/ca.pem:ro",
                            "--volume", f"{unrelated_ca}/ca.pem:/unrelated.pem:ro", "--entrypoint", "sh",
                            image, "-c", CURL_PROBE, "probe", str(peer["port"]))
            fields = dict(line.split("=", 1) for line in output.splitlines())
            for group in ("X25519", "X25519MLKEM768"):
                if fields[group].lower() != group.lower():
                    raise ValueError(f"{image}: forced {group}, got {fields[group]}")
            rows.append({"image": image, **fields})
        return {"checked": datetime.now(timezone.utc).date().isoformat(),
                "platform": platform, "peer_image": PEER_IMAGE, "server": peer["openssl"],
                "server_groups": GROUPS, "clients": rows}
    finally:
        docker("rm", "--force", container)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", default="linux/arm64")
    parser.add_argument("images", nargs="*", help="Fedora or UBI image digests (default: recorded images)")
    args = parser.parse_args()
    images = args.images
    if not images:
        saved = Path(__file__).resolve().parents[1] / "evidence" / "curl-packaging.json"
        images = [row["image"] for row in json.loads(saved.read_text())["clients"]]
    if any("@sha256:" not in image for image in images):
        parser.error("use image digests so the recorded builds can be reproduced")
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(measure(images, args.platform, Path(temp)), indent=2))
