#!/usr/bin/env python3
"""Provision Windows-safe wrappers for a local Cosmopolitan toolchain."""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TOOLCHAINS_ROOT = REPO_ROOT / ".codex-autorunner" / "toolchains" / "cosmocc"
DEFAULT_WRAPPERS_DIR = REPO_ROOT / ".codex-autorunner" / "bin"
WINDOWS_SHELL_CANDIDATES = (
    r"C:\Program Files\Git\bin\bash.exe",
    r"C:\Program Files\Git\usr\bin\bash.exe",
    r"C:\msys64\usr\bin\bash.exe",
)
WrapperStrategy = Literal["bash", "binary"]


@dataclass(frozen=True)
class WrapperSpec:
    command_name: str
    target_path: Path
    strategy: WrapperStrategy


def _version_key(path: Path) -> tuple[int, ...]:
    parts = []
    for piece in path.name.split("."):
        try:
            parts.append(int(piece))
        except ValueError:
            parts.append(-1)
    return tuple(parts)


def resolve_toolchain_root(
    *, toolchain_root: Path | None = None, version: str | None = None
) -> Path:
    if toolchain_root is not None:
        return toolchain_root.expanduser().resolve()
    if version:
        candidate = DEFAULT_TOOLCHAINS_ROOT / version
        if candidate.is_dir():
            return candidate.resolve()
        raise FileNotFoundError(f"Cosmopolitan version not found: {candidate}")
    versions = [
        path for path in DEFAULT_TOOLCHAINS_ROOT.iterdir() if path.is_dir()
    ] if DEFAULT_TOOLCHAINS_ROOT.is_dir() else []
    if not versions:
        raise FileNotFoundError(
            f"No Cosmopolitan toolchains found under {DEFAULT_TOOLCHAINS_ROOT}"
        )
    return max(versions, key=_version_key).resolve()


def classify_tool(path: Path) -> WrapperStrategy:
    header = path.read_bytes()[:4]
    if header.startswith(b"#!"):
        return "bash"
    if header.startswith(b"MZ"):
        return "binary"
    try:
        first_line = path.read_text(encoding="utf-8").splitlines()[0]
    except (OSError, UnicodeDecodeError, IndexError):
        return "binary"
    if first_line.startswith("#!"):
        return "bash"
    return "binary"


def iter_wrapper_specs(toolchain_bin: Path) -> Iterable[WrapperSpec]:
    for path in sorted(toolchain_bin.iterdir(), key=lambda entry: entry.name.lower()):
        if not path.is_file():
            continue
        if path.suffix:
            continue
        yield WrapperSpec(
            command_name=path.name,
            target_path=path.resolve(),
            strategy=classify_tool(path),
        )


def render_wrapper(
    spec: WrapperSpec,
    *,
    repo_root: Path,
    shell_candidates: tuple[str, ...] = WINDOWS_SHELL_CANDIDATES,
) -> str:
    if spec.strategy == "bash":
        return _render_bash_wrapper(spec, shell_candidates=shell_candidates)
    return _render_binary_wrapper(spec, repo_root=repo_root)


def _render_bash_wrapper(
    spec: WrapperSpec, *, shell_candidates: tuple[str, ...]
) -> str:
    runner = REPO_ROOT / "scripts" / "exec_windows_bash.py"
    venv_python = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    lines = [
        "@echo off",
        "setlocal",
        f'set "TARGET={spec.target_path}"',
        f'set "RUNNER={runner}"',
        f'set "VENV_PY={venv_python}"',
        'set "BASH=%COSMOCC_WINDOWS_SHELL%"',
        "if not defined BASH (",
    ]
    for candidate in shell_candidates:
        lines.extend(
            [
                f'  if exist "{candidate}" set "BASH={candidate}"',
                "  if defined BASH goto run",
            ]
        )
    lines.extend(
        [
            ")",
            "if not defined BASH (",
            "  >&2 echo Unable to find a POSIX shell for Cosmopolitan wrapper %~n0.",
            "  >&2 echo Set COSMOCC_WINDOWS_SHELL to a bash.exe path and retry.",
            "  exit /b 1",
            ")",
            ":run",
            'if exist "%VENV_PY%" (',
            '  "%VENV_PY%" "%RUNNER%" "%BASH%" "%TARGET%" %*',
            "  exit /b %ERRORLEVEL%",
            ")",
            "where python >nul 2>nul",
            "if not errorlevel 1 (",
            '  python "%RUNNER%" "%BASH%" "%TARGET%" %*',
            "  exit /b %ERRORLEVEL%",
            ")",
            "where py >nul 2>nul",
            "if not errorlevel 1 (",
            '  py -3 "%RUNNER%" "%BASH%" "%TARGET%" %*',
            "  exit /b %ERRORLEVEL%",
            ")",
            ">&2 echo Unable to find Python to launch Cosmopolitan wrapper %~n0.",
            "exit /b %ERRORLEVEL%",
        ]
    )
    return "\r\n".join(lines) + "\r\n"


def _render_binary_wrapper(spec: WrapperSpec, *, repo_root: Path) -> str:
    runner = repo_root / "scripts" / "exec_windows_binary.py"
    venv_python = repo_root / ".venv" / "Scripts" / "python.exe"
    lines = [
        "@echo off",
        "setlocal",
        f'set "TARGET={spec.target_path}"',
        f'set "RUNNER={runner}"',
        f'set "VENV_PY={venv_python}"',
        'if exist "%VENV_PY%" (',
        '  "%VENV_PY%" "%RUNNER%" "%TARGET%" %*',
        "  exit /b %ERRORLEVEL%",
        ")",
        "where python >nul 2>nul",
        "if not errorlevel 1 (",
        '  python "%RUNNER%" "%TARGET%" %*',
        "  exit /b %ERRORLEVEL%",
        ")",
        "where py >nul 2>nul",
        "if not errorlevel 1 (",
        '  py -3 "%RUNNER%" "%TARGET%" %*',
        "  exit /b %ERRORLEVEL%",
        ")",
        ">&2 echo Unable to find Python to launch Cosmopolitan wrapper %~n0.",
        "exit /b 1",
    ]
    return "\r\n".join(lines) + "\r\n"


def provision_wrappers(
    toolchain_root: Path,
    *,
    wrappers_dir: Path = DEFAULT_WRAPPERS_DIR,
    repo_root: Path = REPO_ROOT,
) -> list[Path]:
    toolchain_bin = toolchain_root / "bin"
    if not toolchain_bin.is_dir():
        raise FileNotFoundError(f"Cosmopolitan bin directory not found: {toolchain_bin}")
    wrappers_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for spec in iter_wrapper_specs(toolchain_bin):
        wrapper_path = wrappers_dir / f"{spec.command_name}.cmd"
        wrapper_path.write_text(
            render_wrapper(spec, repo_root=repo_root),
            encoding="utf-8",
            newline="",
        )
        written.append(wrapper_path)
    return written


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create Windows .cmd wrappers for a Cosmopolitan toolchain."
    )
    parser.add_argument(
        "--toolchain-root",
        type=Path,
        help="Explicit Cosmopolitan toolchain root (defaults to latest local version).",
    )
    parser.add_argument(
        "--version",
        help="Specific Cosmopolitan version under .codex-autorunner/toolchains/cosmocc.",
    )
    parser.add_argument(
        "--wrappers-dir",
        type=Path,
        default=DEFAULT_WRAPPERS_DIR,
        help="Output directory for generated .cmd wrappers.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    toolchain_root = resolve_toolchain_root(
        toolchain_root=args.toolchain_root, version=args.version
    )
    written = provision_wrappers(
        toolchain_root,
        wrappers_dir=args.wrappers_dir.expanduser().resolve(),
    )
    print(f"Provisioned {len(written)} Cosmopolitan wrapper(s) in {args.wrappers_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
