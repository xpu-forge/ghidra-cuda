"""Which grammar the loaders pick for each SM code in a cubin's e_flags.

Each case builds a minimal cubin (tests/synth/generate_synth_cubin.build_cubin)
and imports it headless with no -processor, so the loader's own choice is what
gets recorded. Codes CUDA 13 introduced are pinned here:

* sm_110 is CUDA 13's name for sm_101 (Thor) and must open with that grammar,
  not sm_103's.
* sm_88 decodes as sm_86.
* sm_107 has its own instruction set; no grammar reads it, so the cubin must be
  refused rather than opened with the nearest one.

A fatbin carrying both an unsupported and a supported entry must open the
supported one.

Skipped without GHIDRA_INSTALL_DIR.
"""

from __future__ import annotations

import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = REPO_ROOT / "tests" / "synth"
sys.path.insert(0, str(SCRIPT_DIR))

from generate_synth_cubin import build_cubin  # noqa: E402

# One NOP (sm_70+ encoding) so the .text section is not empty.
NOP = bytes.fromhex("18790000000000000000000000c00f00")

CASES = [
    (0x50, "sm_80"),
    (0x56, "sm_86"),
    (0x58, "sm_88"),
    (0x5A, "sm_90"),
    (0x64, "sm_100"),
    (0x65, "sm_101"),
    (0x67, "sm_103"),
    (0x6B, None),  # sm_107: refused
    (0x6E, "sm_110"),
    (0x78, "sm_120"),
    (0x79, "sm_121"),
    (0x7A, None),  # past sm_121: refused
]


@pytest.fixture(scope="session")
def ghidra() -> Path:
    val = os.environ.get("GHIDRA_INSTALL_DIR")
    g = Path(val) if val else None
    if g is None or not (g / "support" / "analyzeHeadless").is_file():
        pytest.skip("GHIDRA_INSTALL_DIR not set or has no analyzeHeadless")
    return g


def _import(ghidra: Path, binary: Path, loader: str, out: Path) -> str | None:
    with tempfile.TemporaryDirectory() as project:
        subprocess.run(
            [
                str(ghidra / "support" / "analyzeHeadless"),
                project,
                "T",
                "-import",
                str(binary),
                "-loader",
                loader,
                "-noanalysis",
                "-scriptPath",
                str(SCRIPT_DIR),
                "-postScript",
                "PrintLanguage.java",
                str(out),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=600,
        )
    return out.read_text().strip() if out.exists() else None


@pytest.mark.parametrize("code,variant", CASES, ids=[f"0x{c:02X}" for c, _ in CASES])
def test_cubin_language(
    code: int, variant: str | None, ghidra: Path, tmp_path: Path
) -> None:
    cubin = tmp_path / "k.cubin"
    cubin.write_bytes(build_cubin(code, NOP))
    got = _import(ghidra, cubin, "CubinLoader", tmp_path / "lang.txt")
    want = None if variant is None else f"SASS:LE:64:{variant}"
    assert (
        got == want
    ), f"e_flags SM code 0x{code:02X}: loader chose {got!r}, expected {want!r}"


def _fatbin(entries: list[tuple[int, bytes]]) -> bytes:
    """Fatbin container: 16-byte header, then one ELF entry per (sm, cubin)."""
    body = b""
    for sm, elf in entries:
        hdr = bytearray(64)
        struct.pack_into("<HHIQ", hdr, 0, 2, 0x0101, 64, len(elf))
        struct.pack_into("<I", hdr, 28, sm)
        pad = (-len(elf)) % 8
        body += bytes(hdr) + elf + b"\0" * pad
    return struct.pack("<IHHQ", 0xBA55ED50, 1, 16, len(body)) + body


def test_fatbin_skips_unsupported_entry(ghidra: Path, tmp_path: Path) -> None:
    fb = tmp_path / "k.fatbin"
    fb.write_bytes(
        _fatbin([(100, build_cubin(0x64, NOP)), (107, build_cubin(0x6B, NOP))])
    )
    got = _import(ghidra, fb, "FatbinLoader", tmp_path / "lang.txt")
    assert (
        got == "SASS:LE:64:sm_100"
    ), f"fatbin with sm_100 and sm_107 entries opened as {got!r}"
