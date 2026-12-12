#!/usr/bin/env python3
"""Prefill the server address in the Moonfin Smart-TV (webOS) login screen.

The Add Server dialog opens with SERVER_URL already typed, so a TV user only presses Connect.
Both the initial state and the reset done by the "add server" button are patched.

Two upstream layouts are supported (exactly one set of anchors must match):
  - 3.1+ monorepo: packages/app/src/views/Login/Login.js (React hooks: useState / setAddressValue)
  - older:         src/pages/Login.jsx (state object: addressValue / s.addressValue)
If upstream changes again, nothing matches and the build stops instead of shipping an unpatched app.
"""

import os
import sys
from pathlib import Path

DEFAULT_URL = os.environ.get("SERVER_URL", "https://tv.karbono.es:8920").strip().rstrip("/")
MARKER = "jellyfin-lulos: default server"
CANDIDATES = ("packages/app/src/views/Login/Login.js", "src/pages/Login.jsx")


def edit_sets(const):
    return {
        "hooks (packages/app/.../Login.js)": [
            ("\tconst [addressValue, setAddressValue] = useState('');\n",
             f"\tconst [addressValue, setAddressValue] = useState({const});\n"),
            ("\t\tsetAddressValue('');\n\t\tshowChooseStep();\n",
             f"\t\tsetAddressValue({const});\n\t\tshowChooseStep();\n"),
        ],
        "state object (src/pages/Login.jsx)": [
            ("    addressValue: '',\n", f"    addressValue: {const},\n"),
            ("      s.addressValue = ''\n      showChooseStep()\n",
             f"      s.addressValue = {const}\n      showChooseStep()\n"),
        ],
    }


def find_login(root: Path) -> Path:
    found = [root / c for c in CANDIDATES if (root / c).is_file()]
    if len(found) != 1:
        sys.exit(f"ERROR: expected exactly one login view under {root} ({', '.join(CANDIDATES)}), found {len(found)}.\n"
                 "Upstream layout changed; update scripts/patch_moonfin_tv_web_server.py.")
    return found[0]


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
    matching = [(name, edits) for name, edits in edit_sets(const).items()
                if all(text.count(old) == 1 for old, _ in edits)]
    if len(matching) != 1:
        counts = {name: [text.count(old) for old, _ in edits] for name, edits in edit_sets(const).items()}
        sys.exit(f"ERROR: no single known login layout matches {path} (anchor counts: {counts}).\n"
                 "Upstream login view changed; update scripts/patch_moonfin_tv_web_server.py.")
    name, edits = matching[0]
    for old, new in edits:
        text = text.replace(old, new)
    path.write_bytes(text.replace("\n", eol).encode("utf-8"))
    print(f"OK: Patched {path} ({name}) with default server {DEFAULT_URL}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: patch_moonfin_tv_web_server.py <upstream checkout dir | path/to/login view>")
    target = Path(sys.argv[1])
    patch(find_login(target) if target.is_dir() else target)
