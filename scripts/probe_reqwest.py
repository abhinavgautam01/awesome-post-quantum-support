"""Run the published reqwest 0.13.5 lockfile against a loopback TLS 1.3 peer."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import select
import socket
import subprocess
import tarfile
import tempfile
from time import monotonic

CRATE_SHA256 = "16a1cfa75cc186dd73d5818e510e042e40927bccc9c236b061cea97e1eb08029"
CLIENT = """
use std::{env, fs};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    tokio::runtime::Builder::new_current_thread().enable_all().build()?.block_on(probe())
}
async fn probe() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    let url = args.next().unwrap();
    let ca = reqwest::Certificate::from_pem(&fs::read(args.next().unwrap())?)?;
    let client = reqwest::Client::builder().no_proxy().tls_certs_merge([ca]).build()?;
    print!("{}", client.get(url).send().await?.error_for_status()?.text().await?);
    Ok(())
}
"""


def certificates(directory):
    def run(*args):
        subprocess.run(
            ["openssl", *args],
            cwd=directory,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    run(
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-days",
        "2",
        "-subj",
        "/CN=Local research CA",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,keyCertSign,cRLSign",
        "-keyout",
        "ca.key",
        "-out",
        "ca.pem",
    )
    run(
        "req",
        "-new",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-subj",
        "/CN=localhost",
        "-keyout",
        "server.key",
        "-out",
        "server.csr",
    )
    (directory / "ext").write_text(
        "subjectAltName=IP:127.0.0.1,DNS:localhost\nextendedKeyUsage=serverAuth\nkeyUsage=digitalSignature,keyEncipherment\nbasicConstraints=CA:FALSE\n"
    )
    run(
        "x509",
        "-req",
        "-in",
        "server.csr",
        "-CA",
        "ca.pem",
        "-CAkey",
        "ca.key",
        "-CAcreateserial",
        "-days",
        "1",
        "-extfile",
        "ext",
        "-out",
        "server.pem",
    )


def handshake(directory, executable, groups):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    trace = directory / "trace.txt"
    cmd = [
        "openssl",
        "s_server",
        "-accept",
        f"127.0.0.1:{port}",
        "-tls1_3",
        "-cert",
        "server.pem",
        "-key",
        "server.key",
        "-groups",
        groups,
        "-www",
        "-trace",
        "-msgfile",
        str(trace),
        "-naccept",
        "1",
    ]
    with subprocess.Popen(
        cmd,
        cwd=directory,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as server:
        try:
            received = b""
            deadline = monotonic() + 10
            while b"ACCEPT\n" not in received:
                if not select.select(
                    [server.stdout], [], [], max(0, deadline - monotonic())
                )[0]:
                    raise TimeoutError("Local TLS peer did not start")
                chunk = os.read(server.stdout.fileno(), 8192)
                if not chunk:
                    raise RuntimeError(server.stderr.read().decode())
                received += chunk
            response = subprocess.check_output(
                [executable, f"https://127.0.0.1:{port}/", directory / "ca.pem"],
                text=True,
                timeout=20,
            )
            server.wait(timeout=10)
        finally:
            if server.poll() is None:
                server.terminate()
    text = trace.read_text()
    server_hellos = text.split("    ServerHello,")[1:]
    selected = []
    for hello in server_hellos:
        section = hello.split("Header:", 1)[0]
        match = re.search(r"(?:NamedGroup|selected_group):\s*([^\n]+)", section, re.I)
        if match:
            selected.append(match[1].strip())
    if not selected:
        raise ValueError("ServerHello contained no recognizable key share")
    supported = next(
        line.partition(": ")[2]
        for line in response.splitlines()
        if line.startswith("Supported groups:")
    )
    return dict(
        peer_groups=groups,
        client_supported_groups=supported,
        negotiated_group=selected[-1],
        server_hello_groups=selected,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("crate", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.crate.read_bytes()).hexdigest() != CRATE_SHA256:
        raise ValueError("The crate does not match the published digest")
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        with tarfile.open(args.crate) as archive:
            archive.extractall(directory, filter="data")
        project = directory / "reqwest-0.13.5"
        bin_dir = project / "src/bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "provider_probe.rs").write_text(CLIENT)
        with (project / "Cargo.toml").open("a") as f:
            f.write(
                '\n[[bin]]\nname="provider_probe"\npath="src/bin/provider_probe.rs"\n'
            )
        certificates(directory)
        results = []
        for feature, peers in [
            (None, ["X25519MLKEM768:X25519", "X25519MLKEM768"]),
            ("rustls/prefer-post-quantum", ["X25519MLKEM768:X25519", "X25519"]),
        ]:
            cmd = ["cargo", "build", "--locked", "--bin", "provider_probe", "--message-format=json-render-diagnostics"]
            if feature:
                cmd += ["--features", feature]
            output = subprocess.check_output(cmd, cwd=project, text=True)
            artifacts = (json.loads(line) for line in output.splitlines())
            executable, = (item["executable"] for item in artifacts
                           if item["reason"] == "compiler-artifact" and item["target"]["name"] == "provider_probe"
                           and item.get("executable"))
            for groups in peers:
                results.append(
                    dict(
                        additional_feature=feature,
                        **handshake(directory, executable, groups),
                    )
                )
        print(
            json.dumps(
                dict(
                    crate_sha256=CRATE_SHA256,
                    host=platform.system() + " " + platform.machine(),
                    cargo=subprocess.check_output(
                        ["cargo", "--version"], text=True
                    ).strip(),
                    peer=subprocess.check_output(
                        ["openssl", "version"], text=True
                    ).strip(),
                    transport="TLS 1.3 over IPv4 loopback. Client validates a temporary local CA and uses the library default provider.",
                    results=results,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
