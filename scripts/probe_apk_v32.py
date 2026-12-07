"""Check the Android CTS hybrid APK fixtures on an explicitly selected, clean emulator."""

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

CTS = "3d1bf2a7eb2b7aaa4636c854ef481f256c40c2dd"
PACKAGE = "android.appsecurity.cts.tinyapp"
FIXTURES = {
    "valid": ("v32-rsa-2048_2-mldsa-tgt-36-v3-rsa-2048.apk",
              "2a7b48ef9bc5554cd55793ddd13f3e4c237ce13c8679d83daf03269f9cf45699"),
    "invalid ML-DSA": ("v32-mldsa-invalid-sig-rsa-2048_2-v3-rsa-2048.apk",
                       "4a69be4d718940187c8a3ad4d46b819d08b9f8b7287bf1bf62299f49216a14d7"),
    "invalid RSA": ("v32-mldsa-rsa-2048_2-invalid-sig-v3-rsa-2048.apk",
                    "efd97c7a494756278bdba0c826cffec3a69ec55b41e650490c4919368810b6cc"),
}


def probe(adb, root):
    def device(*args):
        return subprocess.check_output([*adb, *args], text=True, timeout=60).strip()

    def installed():
        return "package:" + PACKAGE in device("shell", "pm", "list", "packages", PACKAGE).splitlines()

    if device("shell", "getprop", "ro.boot.qemu") != "1" or installed():
        raise ValueError("Use an emulator without the CTS tinyapp installed")
    result = {"checked": datetime.now(timezone.utc).date().isoformat(), "cts_revision": CTS,
              "api": device("shell", "getprop", "ro.build.version.sdk"),
              "fingerprint": device("shell", "getprop", "ro.build.fingerprint"), "trials": []}
    for case, (name, expected) in FIXTURES.items():
        url = f"https://android.googlesource.com/platform/cts/+/{CTS}/hostsidetests/appsecurity/res/pkgsigverify/{name}?format=TEXT"
        apk = root / name
        data = base64.b64decode(subprocess.check_output(["curl", "-fsSL", "--retry", "2", url]), validate=True)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"CTS digest mismatch for {name}")
        apk.write_bytes(data)
        try:
            attempt = subprocess.run([*adb, "install", "--no-incremental", apk], capture_output=True,
                                     text=True, timeout=60)
            present = installed()
            if present != (attempt.returncode == 0):
                raise RuntimeError("Package list and install status disagree")
            result["trials"].append({"case": case, "apk": name, "sha256": expected, "installed": present,
                                     "exit": attempt.returncode, "verdict": (attempt.stdout + attempt.stderr)
                                     .replace(str(apk), name).strip()})
        finally:
            if installed():
                device("uninstall", PACKAGE)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = probe([args.adb, "-s", args.serial], Path(tmp))
        print(json.dumps(result, indent=2))
        valid, mldsa, rsa = result["trials"]
        if not (valid["installed"] and not mldsa["installed"] and not rsa["installed"]
                and "ML-DSA signature did not verify" in mldsa["verdict"]
                and "RSA signature did not verify" in rsa["verdict"]):
            raise SystemExit("Package-manager verdicts differ from the expected v3.2 results")
