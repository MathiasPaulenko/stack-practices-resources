#!/usr/bin/env python3
"""Probe client-visible Sentinel failover behavior from inside the Docker network."""

import argparse
import json
import socket
import threading
import time
from pathlib import Path

SENTINELS = [("172.42.0.21", 26379), ("172.42.0.22", 26379), ("172.42.0.23", 26379)]
INITIAL_PRIMARY = ("172.42.0.10", 6379)


class RedisServerError(Exception):
    pass


class AmbiguousWrite(Exception):
    pass


def encode_command(*parts):
    encoded = [f"*{len(parts)}\r\n".encode()]
    for part in parts:
        if isinstance(part, bytes):
            value = part
        else:
            value = str(part).encode()
        encoded.append(f"${len(value)}\r\n".encode())
        encoded.append(value + b"\r\n")
    return b"".join(encoded)


class RedisConnection:
    def __init__(self, host, port, timeout=0.25):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock = None
        self.buffer = b""

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            finally:
                self.sock = None

    def _read_more(self):
        chunk = self.sock.recv(4096)
        if not chunk:
            raise ConnectionError("connection closed")
        self.buffer += chunk

    def _read_line(self):
        while b"\r\n" not in self.buffer:
            self._read_more()
        line, self.buffer = self.buffer.split(b"\r\n", 1)
        return line

    def _read_exact(self, size):
        while len(self.buffer) < size + 2:
            self._read_more()
        payload = self.buffer[:size]
        terminator = self.buffer[size:size + 2]
        self.buffer = self.buffer[size + 2:]
        if terminator != b"\r\n":
            raise ConnectionError("invalid RESP terminator")
        return payload

    def _parse(self):
        prefix = self._read_line()
        kind = prefix[:1]
        body = prefix[1:]
        if kind == b"+":
            return body.decode(errors="replace")
        if kind == b"-":
            raise RedisServerError(body.decode(errors="replace"))
        if kind == b":":
            return int(body)
        if kind == b"$":
            length = int(body)
            if length == -1:
                return None
            return self._read_exact(length)
        if kind == b"*":
            length = int(body)
            if length == -1:
                return None
            return [self._parse() for _ in range(length)]
        raise ConnectionError(f"unknown RESP type {kind!r}")

    def command(self, *parts):
        self.connect()
        try:
            self.sock.sendall(encode_command(*parts))
            try:
                return self._parse()
            except (socket.timeout, TimeoutError) as exc:
                raise AmbiguousWrite("write sent but response timed out") from exc
            except ConnectionError as exc:
                raise AmbiguousWrite(f"write sent but connection broke before response: {exc}") from exc
        finally:
            self.close()


def redis_command(host, port, *parts, timeout=0.25):
    conn = RedisConnection(host, port, timeout=timeout)
    return conn.command(*parts)


def decode_text(value):
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    return str(value)


def query_master(timeout=0.25):
    last_error = None
    for host, port in SENTINELS:
        try:
            response = redis_command(host, port, "SENTINEL", "get-master-addr-by-name", "mymaster", timeout=timeout)
            if response and len(response) == 2:
                return decode_text(response[0]), int(decode_text(response[1]))
        except Exception as exc:  # sentinel rotation is deliberate
            last_error = str(exc)
    raise ConnectionError(f"no sentinel answered: {last_error}")


def attempt_write(host, port, key, value, timeout=0.25):
    try:
        response = redis_command(host, port, "SET", key, value, timeout=timeout)
        return "ok", decode_text(response), f"{host}:{port}"
    except AmbiguousWrite as exc:
        return "ambiguous", str(exc), f"{host}:{port}"
    except RedisServerError as exc:
        return "rejected", str(exc), f"{host}:{port}"
    except Exception as exc:
        return "rejected", str(exc), f"{host}:{port}"


class EventWriter:
    def __init__(self, output):
        self.path = Path(output)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("w", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, event):
        with self.lock:
            self.file.write(json.dumps(event, sort_keys=True) + "\n")
            self.file.flush()

    def close(self):
        with self.lock:
            self.file.close()


def sentinel_loop(writer, end_monotonic, interval):
    seq = 0
    while time.monotonic() < end_monotonic:
        loop_started = time.monotonic()
        wall = time.time()
        seq += 1
        try:
            master_host, master_port = query_master()
            outcome, detail, endpoint = attempt_write(
                master_host,
                master_port,
                f"sentinel-probe:{seq}",
                f"{wall}:{seq}",
            )
            master = f"{master_host}:{master_port}"
        except Exception as exc:
            outcome, detail, endpoint, master = "rejected", str(exc), "sentinel", "unknown"
        writer.write({
            "kind": "sentinel",
            "wallTime": wall,
            "elapsedMs": int((loop_started - START_MONOTONIC) * 1000),
            "seq": seq,
            "outcome": outcome,
            "detail": detail[:160],
            "endpoint": endpoint,
            "announcedMaster": master,
        })
        elapsed = time.monotonic() - loop_started
        time.sleep(max(0.0, interval - elapsed))


def direct_loop(writer, end_monotonic, interval):
    seq = 0
    host, port = INITIAL_PRIMARY
    while time.monotonic() < end_monotonic:
        loop_started = time.monotonic()
        wall = time.time()
        seq += 1
        outcome, detail, endpoint = attempt_write(host, port, f"direct-probe:{seq}", f"{wall}:{seq}")
        writer.write({
            "kind": "direct",
            "wallTime": wall,
            "elapsedMs": int((loop_started - START_MONOTONIC) * 1000),
            "seq": seq,
            "outcome": outcome,
            "detail": detail[:160],
            "endpoint": endpoint,
            "announcedMaster": "fixed",
        })
        elapsed = time.monotonic() - loop_started
        time.sleep(max(0.0, interval - elapsed))


START_MONOTONIC = time.monotonic()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=float, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--interval", type=float, default=0.15)
    args = parser.parse_args()

    writer = EventWriter(args.output)
    end = time.monotonic() + args.duration
    threads = [
        threading.Thread(target=sentinel_loop, args=(writer, end, args.interval), daemon=True),
        threading.Thread(target=direct_loop, args=(writer, end, args.interval * 2), daemon=True),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    writer.close()


if __name__ == "__main__":
    main()
