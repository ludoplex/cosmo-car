#!/usr/bin/env python3
"""Cross-platform repo bootstrap without relying on shell-specific make entrypoints."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
VENV_DIR = REPO_ROOT / ".venv"
VENV_PYTHON = VENV_DIR / ("Scripts" if os.name == "nt" else "bin") / (
    "python.exe" if os.name == "nt" else "python"
)


def run(cmd: list[str], *, cwd: Path = REPO_ROOT) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def ensure_venv() -> None:
    if VENV_PYTHON.exists():
        return
    run([sys.executable, "-m", "venv", str(VENV_DIR)])


def ensure_node_deps() -> None:
    if shutil.which("pnpm"):
        run(["pnpm", "install"])
        return
    if shutil.which("corepack"):
        run(["corepack", "enable"])
        run(["corepack", "prepare", "pnpm@9.15.4", "--activate"])
        run(["pnpm", "install"])
        return
    raise RuntimeError("Missing pnpm. Install pnpm or enable corepack.")


def main() -> int:
    ensure_venv()
    run([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"])
    run([str(VENV_PYTHON), "-m", "pip", "install", "-e", ".[dev]"])
    ensure_node_deps()
    run(["git", "config", "core.hooksPath", ".githooks"])
    if os.name == "nt":
        toolchain_root = (
            REPO_ROOT / ".codex-autorunner" / "toolchains" / "cosmocc"
        )
        if toolchain_root.is_dir():
            run([str(VENV_PYTHON), "scripts/provision_cosmocc_wrappers.py"])
    print("Bootstrap complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
