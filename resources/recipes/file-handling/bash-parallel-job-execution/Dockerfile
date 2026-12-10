FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends parallel gawk procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /work
