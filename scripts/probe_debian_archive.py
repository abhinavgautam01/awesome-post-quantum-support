"""Verify fresh Debian InRelease files with APT and identify their valid archive signing keys."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

# SHA-256 of each InRelease at snapshot.debian.org/archive/debian/20261123T000000Z.
SNAPSHOT = {"bookworm": "77737fa4b34f2693e982cc9ee35736816c35a7778fc2d326cc1bbf5b301fe1aa",
            "trixie": "bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870"}
KEYRING = "/usr/share/keyrings/debian-archive-keyring.gpg"
APT = r"""
set -eu
suite=$1
repo=/tmp/archive
mkdir -p "$repo/dists/$suite"
cat > /tmp/probe.sources <<EOF
Types: deb
URIs: file:$repo
Suites: $suite
Components: main
Targets: ReleaseOnly
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
EOF
for trial in original modified; do
    mkdir -p "/tmp/$trial/lists/partial"
    cp "/input/$trial" "$repo/dists/$suite/InRelease"
    status=0
    LC_ALL=C apt-get -o Dir::Etc::sourcelist=/tmp/probe.sources -o Dir::Etc::sourceparts=- \
        -o Dir::State::lists="/tmp/$trial/lists" -o APT::Update::Error-Mode=any \
        -o Debug::Acquire::gpgv=true update >"/tmp/$trial.log" 2>&1 || status=$?
    if [ "$trial" = original ]; then
        test "$status" = 0 && cmp "/input/original" /tmp/original/lists/*_InRelease || {
            cat /tmp/original.log >&2; exit 1;
        }
    else
        test "$status" = 100 && grep -Eiq 'BADSIG|Bad signature|Bad digest|Message has been manipulated' /tmp/modified.log || {
            cat /tmp/modified.log >&2; exit 1;
        }
    fi
    echo "$trial=$status"
done
dpkg-query -W -f='${Package}=${Version}\n' apt debian-archive-keyring
if command -v sqv >/dev/null; then dpkg-query -W -f='sqv=${Version}\n' sqv
else dpkg-query -W -f='gpgv=${Version}\n' gpgv; fi
"""


def check(suite, root):
    url = f"https://deb.debian.org/debian/dists/{suite}/InRelease"
    source = root / "original"
    subprocess.run(["curl", "-fsSL", "--retry", "2", "-H", "Cache-Control: no-cache", url,
                    "-o", source], check=True)
    data = source.read_bytes()
    changed, count = re.subn(rb"(?m)^(Version: [^\n]+)$", rb"\1-probe", data)
    if count != 1:
        raise ValueError("Expected one signed Version field")
    (root / "modified").write_bytes(changed)
    image = f"debian:{suite}-slim"
    subprocess.run(["docker", "pull", "--platform", "linux/arm64", image], check=True, stdout=subprocess.DEVNULL)
    digest = subprocess.check_output(["docker", "image", "inspect", "--format",
                                      "{{index .RepoDigests 0}}", image], text=True).strip()
    docker = ["docker", "run", "--rm", "--network", "none", "--platform", "linux/arm64"]
    raw = subprocess.check_output([*docker, "-v", f"{root}:/input:ro", digest, "sh", "-c", APT,
                                   "probe", suite], text=True)
    apt = dict(line.split("=", 1) for line in raw.splitlines())
    ring = root / "keyring.gpg"
    ring.write_bytes(subprocess.check_output([*docker, digest, "cat", KEYRING]))
    listing = subprocess.check_output(["gpg", "--batch", "--homedir", root, "--with-colons",
                                       "--show-keys", "--with-subkey-fingerprint", ring], text=True)
    keys = {}
    for line in listing.splitlines():
        cols = line.split(":")
        if cols[0] in ("pub", "sub"):
            details = {"bits": int(cols[2]), "algorithm_id": int(cols[3]), "curve": cols[16] or None}
        if cols[0] == "fpr":
            keys[cols[9]] = details
    valid = subprocess.check_output(["gpgv", "--homedir", root, "--keyring", ring,
                                     "--status-fd", "1", source], text=True)
    signers = [line.split()[2] for line in valid.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
    if not signers:
        raise RuntimeError("No verified signing keys")
    sha = hashlib.sha256(data).hexdigest()
    return {"url": url, "release_headers": dict(re.findall(r"^(Version|Date|Codename): (.+)$",
            data.decode(), re.M)), "sha256": sha, "snapshot_2026_11_23_sha256": SNAPSHOT[suite],
            "matches_snapshot": sha == SNAPSHOT[suite], "apt_image": digest, "apt": apt,
            "keyring_sha256": hashlib.sha256(ring.read_bytes()).hexdigest(),
            "valid_signers": [{"fingerprint": fpr, **keys[fpr]} for fpr in signers]}


if __name__ == "__main__":
    results = {"checked": datetime.now(timezone.utc).date().isoformat(), "architecture": "arm64", "suites": {}}
    for suite in SNAPSHOT:
        with tempfile.TemporaryDirectory() as tmp:
            results["suites"][suite] = check(suite, Path(tmp))
    print(json.dumps(results, indent=2))
