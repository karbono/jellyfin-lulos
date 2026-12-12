#!/usr/bin/env python3
"""Check that a Moonfin package (.apk, .wgt, .ipk) contains the preconfigured server URL.

Scans every file recursively, opening nested zip/tar/gzip/ar containers (an .ipk is an ar
archive holding data.tar.gz; Flutter keeps Dart strings in lib/*/libapp.so).

Strict: the URL must be found where the patch puts it, not just anywhere in the package:
  .apk        -> a lib/<abi>/libapp.so (Dart AOT, patched server_repository.dart)
  .ipk / .wgt -> a .js bundle (patched Login.jsx)
"""

import gzip
import io
import os
import re
import sys
import tarfile
import zipfile
from pathlib import Path

URL = os.environ.get("SERVER_URL", "https://tv.karbono.es:8920").strip().rstrip("/").encode()
EXPECTED = {
    ".apk": re.compile(r"^lib/[^/!]+/libapp\.so$"),  # top level: the library Android loads
    ".ipk": re.compile(r"\.js$"),
    ".wgt": re.compile(r"\.js$"),
}


def ar_members(data: bytes):
    pos = 8
    while pos + 60 <= len(data):
        size = int(data[pos + 48 : pos + 58].strip() or 0)
        yield data[pos + 60 : pos + 60 + size]
        pos += 60 + size + (size & 1)


def scan(data: bytes, path: str = "", depth: int = 0) -> list:
    """Return the member paths (innermost leaf files) whose bytes contain URL."""
    if depth > 4:
        return [path] if URL in data else []
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                return [h for n in zf.namelist()
                        for h in scan(zf.read(n), f"{path}!/{n}" if path else n, depth + 1)]
        except zipfile.BadZipFile:
            pass
    elif data[:2] == b"\x1f\x8b":
        try:
            return scan(gzip.decompress(data), path, depth + 1)
        except OSError:
            pass
    elif data[:8] == b"!<arch>\n":
        return [h for i, m in enumerate(ar_members(data)) for h in scan(m, f"{path}#ar{i}", depth + 1)]
    elif data[257:262] == b"ustar":
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            return [h for m in tf.getmembers() if m.isfile()
                    for h in scan(tf.extractfile(m).read(), f"{path}!/{m.name}" if path else m.name, depth + 1)]
    return [path] if URL in data else []


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: verify_moonfin.py <package> [package ...]")
    for arg in sys.argv[1:]:
        p = Path(arg)
        if not p.is_file():
            sys.exit(f"ERROR: not found: {p}")
        expected = EXPECTED.get(p.suffix.lower())
        if expected is None:
            sys.exit(f"ERROR: unsupported package type: {p.name}")
        hits = scan(p.read_bytes())
        good = [h for h in hits if expected.search(h)]
        if not good:
            where = ", ".join(hits) if hits else "nowhere"
            sys.exit(f"ERROR: {URL.decode()} not in the expected place ({expected.pattern}) of {p.name}; found: {where}")
        print(f"OK: Verified {URL.decode()} in {p.name}: {', '.join(good)}")
