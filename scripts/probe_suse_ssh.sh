#!/bin/sh
set -eu
# sshd's StrictModes checks the parents of the test authorized key file.
probe_dir=$(mktemp -d /root/ssh-policy.XXXXXXXX)
trap 'rm -rf "$probe_dir"' EXIT
cd "$probe_dir"
ssh-keygen -q -t ed25519 -N '' -f host
ssh-keygen -q -t ed25519 -N '' -f client
sed 's/^/probe /' host.pub > known_hosts
for mode in default mlkem; do
    extra=''
    if [ "$mode" = mlkem ]; then extra='-o KexAlgorithms=mlkem768x25519-sha256'; fi
    echo "$mode"
    peer="/usr/sbin/sshd -i -e -h $probe_dir/host -o UsePAM=no -o PermitRootLogin=prohibit-password -o AuthorizedKeysFile=$probe_dir/client.pub $extra"
    if ! ssh -vv -o BatchMode=yes -o HostKeyAlias=probe -o StrictHostKeyChecking=yes \
        -o "UserKnownHostsFile=$probe_dir/known_hosts" -o IdentitiesOnly=yes -i client \
        -o "ProxyCommand=$peer" root@probe 'echo verified' 2>connection.log; then
        tail -20 connection.log >&2
        exit 1
    fi
    grep -E 'kex: algorithm:|kex: host key algorithm:|Authenticated to' connection.log
done
