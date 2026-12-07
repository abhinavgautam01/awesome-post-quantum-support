FROM python@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
RUN apt-get update && apt-get install -y --no-install-recommends golang-go git openssl \
    && rm -rf /var/lib/apt/lists/*
COPY packaging_peer.py probe_debian_transports.py probe_go_modules.py /probe/
ENTRYPOINT ["python", "/probe/probe_go_modules.py"]
