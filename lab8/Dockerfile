FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    qemu-system-arm \
    procps \
    nmon \
    linux-perf \
    python3 \
    python3-matplotlib \
    netcat-openbsd \
    iproute2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
