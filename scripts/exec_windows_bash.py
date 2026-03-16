#!/usr/bin/env python3
"""Launch a shell-script entrypoint via bash with Windows paths normalized."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def _windows_to_posix(value: str) -> str:
    path = Path(value)
    drive = path.drive
    if len(drive) == 2 and drive[1] == ":":
        suffix = path.as_posix()[2:]
        return f"/{drive[0].lower()}{suffix}"
    return value.replace("\\", "/")


def _normalize_arg(value: str) -> str:
    if len(value) >= 3 and value[1:3] == ":\\":
        return _windows_to_posix(value)
    if len(value) >= 3 and value[1:3] == ":/":
        return _windows_to_posix(value)
    return value


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(
            "usage: exec_windows_bash.py <bash> <target> [args...]",
            file=sys.stderr,
        )
        return 2
    bash = Path(argv[1]).expanduser()
    target = Path(argv[2]).expanduser()
    if not bash.exists():
        print(f"bash not found: {bash}", file=sys.stderr)
        return 1
    if not target.exists():
        print(f"target not found: {target}", file=sys.stderr)
        return 1
    cmd = [str(bash), _windows_to_posix(str(target))]
    cmd.extend(_normalize_arg(arg) for arg in argv[3:])
    result = subprocess.run(cmd, check=False)
    return int(result.returncode)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
