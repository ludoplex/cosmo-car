#!/usr/bin/env python3
"""Execute a Windows binary path exactly, without shell file-association fallback."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: exec_windows_binary.py <target> [args...]", file=sys.stderr)
        return 2
    target = Path(argv[1]).expanduser()
    if not target.exists():
        print(f"target not found: {target}", file=sys.stderr)
        return 1
    result = subprocess.run([str(target), *argv[2:]], check=False)
    return int(result.returncode)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
