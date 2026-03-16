from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "provision_cosmocc_wrappers.py"
)
SPEC = importlib.util.spec_from_file_location("provision_cosmocc_wrappers", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def test_classify_tool_detects_shell_wrapper(tmp_path: Path) -> None:
    script = tmp_path / "cosmocc"
    script.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")

    assert MODULE.classify_tool(script) == "bash"


def test_classify_tool_detects_binary_wrapper(tmp_path: Path) -> None:
    binary = tmp_path / "make"
    binary.write_bytes(b"MZ\x90\x00rest")

    assert MODULE.classify_tool(binary) == "binary"


def test_iter_wrapper_specs_only_wraps_extensionless_tools(tmp_path: Path) -> None:
    toolchain_bin = tmp_path / "bin"
    toolchain_bin.mkdir()
    (toolchain_bin / "make").write_bytes(b"MZ\x90\x00rest")
    (toolchain_bin / "cosmocc").write_text("#!/bin/sh\n", encoding="utf-8")
    (toolchain_bin / "echo.ape").write_bytes(b"MZ\x90\x00rest")

    specs = list(MODULE.iter_wrapper_specs(toolchain_bin))

    assert [spec.command_name for spec in specs] == ["cosmocc", "make"]
    assert [spec.strategy for spec in specs] == ["bash", "binary"]


def test_render_wrapper_uses_expected_launcher_for_bash_tool(tmp_path: Path) -> None:
    spec = MODULE.WrapperSpec(
        command_name="cosmocc",
        target_path=tmp_path / "cosmocc",
        strategy="bash",
    )

    rendered = MODULE.render_wrapper(spec, repo_root=tmp_path)

    assert "COSMOCC_WINDOWS_SHELL" in rendered
    assert "exec_windows_bash.py" in rendered
    assert str(spec.target_path) in rendered


def test_provision_wrappers_writes_cmd_files(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    toolchain_root = repo_root / ".codex-autorunner" / "toolchains" / "cosmocc" / "4.0.2"
    toolchain_bin = toolchain_root / "bin"
    wrappers_dir = repo_root / ".codex-autorunner" / "bin"
    toolchain_bin.mkdir(parents=True)
    (toolchain_bin / "make").write_bytes(b"MZ\x90\x00rest")
    (toolchain_bin / "cosmocc").write_text("#!/bin/sh\n", encoding="utf-8")

    written = MODULE.provision_wrappers(
        toolchain_root,
        wrappers_dir=wrappers_dir,
        repo_root=repo_root,
    )

    assert [path.name for path in written] == ["cosmocc.cmd", "make.cmd"]
    assert (wrappers_dir / "make.cmd").exists()
    assert (wrappers_dir / "cosmocc.cmd").exists()
