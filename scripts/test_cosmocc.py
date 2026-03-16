#!/usr/bin/env python3
"""Smoke test Cosmopolitan prebuilts on Windows and WSL for this repo.

Upstream `jart/cosmopolitan` guidance says WSL should disable
`/proc/sys/fs/binfmt_misc/WSLInterop` before running APE safely. This
script does not mutate that global WSL setting unless explicitly asked.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
WRAPPERS_DIR = REPO_ROOT / ".codex-autorunner" / "bin"
TOOLCHAIN_ROOT = REPO_ROOT / ".codex-autorunner" / "toolchains" / "cosmocc" / "4.0.2"
SMOKE_DIR = REPO_ROOT / ".codex-autorunner" / "smoke" / "windows"
HELLO_C = SMOKE_DIR / "hello.c"


def run(cmd: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd))
    return subprocess.run(
        cmd,
        cwd=cwd or REPO_ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def ensure_fixture() -> None:
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    if not HELLO_C.exists():
        HELLO_C.write_text("int main(void){return 0;}\n", encoding="utf-8")


def windows_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = str(WRAPPERS_DIR) + os.pathsep + env.get("PATH", "")
    return env


def run_windows_smoke() -> None:
    ensure_fixture()
    make_cmd = WRAPPERS_DIR / "make.cmd"
    cosmocc_cmd = WRAPPERS_DIR / "cosmocc.cmd"
    print(run([str(make_cmd), "--version"]).stdout.strip())
    print(run([str(cosmocc_cmd), "--version"], cwd=SMOKE_DIR).stdout.strip())
    for name in ("hello.com", "hello.com.dbg", "hello.aarch64.elf"):
        target = SMOKE_DIR / name
        if target.exists():
            target.unlink()
    run([str(cosmocc_cmd), "-o", "hello.com", "hello.c"], cwd=SMOKE_DIR)
    run([str(SMOKE_DIR / "hello.com")])


def windows_to_wsl(path: Path) -> str:
    resolved = path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    tail = resolved.as_posix()[2:]
    return f"/mnt/{drive}{tail}"


def run_wsl_smoke(*, disable_interop: bool) -> None:
    ensure_fixture()
    wsl_smoke_dir = windows_to_wsl(SMOKE_DIR)
    wsl_toolchain = windows_to_wsl(TOOLCHAIN_ROOT / "bin" / "cosmocc")
    script_lines = ["set -e"]
    if disable_interop:
        script_lines.append(
            'sudo sh -c "echo -1 > /proc/sys/fs/binfmt_misc/WSLInterop"'
        )
    else:
        print(
            "WSL smoke leaves WSLInterop unchanged. "
            "Upstream guidance says disabling it is the safe configuration."
        )
    script_lines.extend(
        [
            f"cd {wsl_smoke_dir}",
            "rm -f hello-wsl hello-wsl.dbg hello-wsl.com hello-wsl.aarch64.elf",
            f"{wsl_toolchain} -o hello-wsl hello.c",
            "./hello-wsl",
        ]
    )
    script = "\n".join(script_lines)
    result = subprocess.run(
        ["wsl.exe", "bash", "-lc", script],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke test local Cosmopolitan setup.")
    parser.add_argument(
        "--mode",
        choices=("windows", "wsl", "all"),
        default="all",
        help="Which smoke tests to run.",
    )
    parser.add_argument(
        "--wsl-disable-interop",
        action="store_true",
        help=(
            "Best-effort apply the upstream WSLInterop disable step before the "
            "WSL smoke test."
        ),
    )
    args = parser.parse_args(argv)

    if args.mode in {"windows", "all"}:
        run_windows_smoke()
    if args.mode in {"wsl", "all"}:
        run_wsl_smoke(disable_interop=args.wsl_disable_interop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
