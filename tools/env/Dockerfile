FROM --platform=linux/amd64 ubuntu:22.04
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git python3 python3-pip python-is-python3 xz-utils wget ca-certificates \
    make cmake libc6-i386 file bc unzip git-lfs ninja-build pkg-config libglib2.0-0 libgirepository-1.0-1 && rm -rf /var/lib/apt/lists/*
RUN pip3 install pycryptodomex configobj toml fdt
WORKDIR /work
