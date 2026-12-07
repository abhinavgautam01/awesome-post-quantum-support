FROM python@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e AS python
FROM rust@sha256:df62ac7989cb1de3fe91497ed50fdb5148534baafcb75bdabef0a5f7b965f7a2
COPY --from=python /usr/local/ /usr/local/
RUN apt-get update && apt-get install -y --no-install-recommends cargo curl git \
    && rm -rf /var/lib/apt/lists/*
RUN rustup toolchain install "$(/usr/bin/cargo --version | cut -d' ' -f2)" --profile minimal
ENV PQ_DEBIAN_TRANSPORTS_IMAGE=1
COPY packaging_peer.py probe_debian_transports.py /probe/
ENTRYPOINT ["/usr/local/bin/python3", "/probe/probe_debian_transports.py"]
