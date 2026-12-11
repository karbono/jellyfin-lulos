#!/usr/bin/env python3
"""Prefill the server address in Moonfin Smart-TV (webOS / Tizen) Login.jsx.

The Add Server dialog opens with SERVER_URL already typed, so a TV user only presses Connect.
Both the initial state and the reset done by the "add server" button are patched.
"""

import os
import sys
from pathlib import Path

DEFAULT_URL = os.environ.get("SERVER_URL", "https://tv.karbono.es:8920").strip().rstrip("/")
MARKER = "jellyfin-lulos: default server"


def patch(path: Path) -> None:
    raw = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    if MARKER in text:
        print(f"OK: {path} already patched")
        return
    if any(c in DEFAULT_URL for c in "'\"\\`$\n"):
        sys.exit("ERROR: SERVER_URL contains characters unsafe for a JS string literal.")
    const = f"/* {MARKER} */ '{DEFAULT_URL}'"
    edits = [
        ("    addressValue: '',\n", f"    addressValue: {const},\n"),
        ("      s.addressValue = ''\n      showChooseStep()\n", f"      s.addressValue = {const}\n      showChooseStep()\n"),
    ]
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(
                f"ERROR: expected exactly one {old.strip()!r} in {path}, found {text.count(old)}.\n"
                "Upstream Login.jsx changed; update scripts/patch_moonfin_tv_web_server.py."
            )
        text = text.replace(old, new)
    path.write_bytes(text.replace("\n", eol).encode("utf-8"))
    print(f"OK: Patched {path} with default server {DEFAULT_URL}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: patch_moonfin_tv_web_server.py <path/to/src/pages/Login.jsx>")
    patch(Path(sys.argv[1]))
