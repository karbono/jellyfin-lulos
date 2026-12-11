#!/usr/bin/env python3
"""Seed the default Jellyfin server in Moonfin-Core (Flutter: Android phone/TV).

Patches lib/auth/repositories/server_repository.dart: on the first loadStoredServers() with no
saved server, addServer(SERVER_URL) is called once per process, so the app opens on that
server's user list and only a sign-in is needed. Same idea as patch_tv_server.py.
"""

import os
import re
import sys
from pathlib import Path

DEFAULT_URL = os.environ.get("SERVER_URL", "https://tv.karbono.es:8920").strip().rstrip("/")
MARKER = "jellyfin-lulos: default server"

# End of loadStoredServers(): last loop statement, loop close, method close, then getServer().
ANCHOR = re.compile(
    r"(      seenEndpoints\[endpointKey\] = normalizedServer\.id;\n"
    r"      _servers\.add\(normalizedServer\);\n"
    r"    \}\n)"
    r"(  \}\n\n"
    r"  Server\? getServer\(String serverId\) \{\n)"
)
DECL = re.compile(r"(\n  Future<void> loadStoredServers\(\) async \{\n)")


def patch(path: Path) -> None:
    raw = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    if MARKER in text:
        print(f"OK: {path} already patched")
        return
    if "'" in DEFAULT_URL or "$" in DEFAULT_URL or "\\" in DEFAULT_URL:
        sys.exit("ERROR: SERVER_URL contains characters unsafe for a Dart string literal.")

    seed = (
        f"\n    // {MARKER}\n"
        f"    if (_servers.isEmpty && !_defaultServerSeeded) {{\n"
        f"      _defaultServerSeeded = true;\n"
        f"      try {{\n"
        f"        await addServer('{DEFAULT_URL}');\n"
        f"      }} catch (_) {{\n"
        f"        // Offline or unreachable: the normal add-server screen still works.\n"
        f"      }}\n"
        f"    }}\n"
    )
    text, n1 = ANCHOR.subn(lambda m: m.group(1) + seed + m.group(2), text, count=1)
    text, n2 = DECL.subn(lambda m: "\n  bool _defaultServerSeeded = false;\n" + m.group(1), text, count=1)
    if n1 != 1 or n2 != 1:
        sys.exit(
            f"ERROR: loadStoredServers() not found as expected in {path} (end={n1}, decl={n2}).\n"
            "Upstream server_repository.dart changed; update scripts/patch_moonfin_server.py."
        )
    if DEFAULT_URL not in text:
        sys.exit("ERROR: patched file lacks the server URL.")
    path.write_bytes(text.replace("\n", eol).encode("utf-8"))
    print(f"OK: Patched {path} with default server {DEFAULT_URL}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: patch_moonfin_server.py <path/to/server_repository.dart>")
    patch(Path(sys.argv[1]))
