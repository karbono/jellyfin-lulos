#!/usr/bin/env python3
"""Check that a Moonfin package (.apk, .wgt, .ipk) contains the preconfigured server URL.

Scans every file recursively, opening nested zip/tar/gzip/ar containers (an .ipk is an ar
archive holding data.tar.gz; Flutter keeps Dart strings in lib/*/libapp.so).
"""

import gzip
import io
import os
import sys
import tarfile
import zipfile
from pathlib import Path

URL = os.environ.get("SERVER_URL", "https://tv.karbono.es:8920").strip().rstrip("/").encode()


def ar_members(data: bytes):
    pos = 8
    while pos + 60 <= len(data):
        size = int(data[pos + 48 : pos + 58].strip() or 0)
        yield data[pos + 60 : pos + 60 + size]
        pos += 60 + size + (size & 1)


def scan(data: bytes, depth: int = 0) -> bool:
    if URL in data:
        return True
    if depth > 4:
        return False
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                return any(scan(zf.read(n), depth + 1) for n in zf.namelist())
        except zipfile.BadZipFile:
            return False
    if data[:2] == b"\x1f\x8b":
        try:
            return scan(gzip.decompress(data), depth + 1)
        except OSError:
            return False
    if data[:8] == b"!<arch>\n":
        return any(scan(m, depth + 1) for m in ar_members(data))
    if data[257:262] == b"ustar":
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            return any(scan(tf.extractfile(m).read(), depth + 1) for m in tf.getmembers() if m.isfile())
    return False


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: verify_moonfin.py <package> [package ...]")
    for arg in sys.argv[1:]:
        p = Path(arg)
        if not p.is_file():
            sys.exit(f"ERROR: not found: {p}")
        if not scan(p.read_bytes()):
            sys.exit(f"ERROR: {URL.decode()} not found in {p.name}")
        print(f"OK: Verified {URL.decode()} in {p.name}")
