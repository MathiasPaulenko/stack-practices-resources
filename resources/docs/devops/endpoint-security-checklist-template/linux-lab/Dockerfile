# Pinned osquery 5.24.1 on Linux, for running the posix-tagged queries for real.
# The Windows host evidence covers [windows] and [all]; this container covers
# [linux] and [macos+linux] on a real Linux kernel. macOS-only tables (alf)
# remain schema-validated only — there is no macOS host in this lab.
FROM ubuntu:24.04

ARG OSQUERY_VERSION=5.24.1

RUN apt-get update \
  && apt-get install -y --no-install-recommends python3 ca-certificates curl \
  && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL -o /tmp/osquery.deb \
      "https://github.com/osquery/osquery/releases/download/${OSQUERY_VERSION}/osquery_${OSQUERY_VERSION}-1.linux_amd64.deb" \
  && dpkg -i /tmp/osquery.deb \
  && rm /tmp/osquery.deb \
  && osqueryi --version
