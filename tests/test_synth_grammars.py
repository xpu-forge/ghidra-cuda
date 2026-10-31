"""End-to-end grammar self-tests for every supported ISA.

For each SM variant (sm_60 / sm_70 / sm_72 / sm_75 / sm_80 / sm_90 / sm_100 / sm_101 / sm_103 / sm_120) we
generate a synthetic CUDA cubin containing one canonical instruction per
constructor in the grammar, then drive Ghidra's `analyzeHeadless` to load
and disassemble it. The verifier script asserts that every instruction
decodes to the expected mnemonic prefix. A pass means: all .sinc constructors
are reachable, their bit patterns are unambiguous, and SLEIGH compiles them
correctly.

This catches grammar regressions (collisions between constructors, broken
field references, mistyped opcodes) without needing nvcc or a GPU. It does
NOT verify that the opcode values match what nvcc actually emits — that's
the job of the real-cubin tests in CI which compile via Docker and diff
against `nvdisasm` output.

Requires GHIDRA_INSTALL_DIR to be set; tests are skipped otherwise so the
existing `test-python` CI job (which has no Ghidra) keeps passing.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATOR = REPO_ROOT / "tests" / "synth" / "generate_synth_cubin.py"
SCRIPT_DIR = REPO_ROOT / "tests" / "synth"

VARIANTS = [
    ("sm_60", "sass_sm60"),
    ("sm_70", "sass_sm70"),
    ("sm_72", "sass_sm72"),
    ("sm_75", "sass_sm75"),
    ("sm_80", "sass_sm80"),
    ("sm_90", "sass_sm90"),
    ("sm_100", "sass_sm100"),
    ("sm_101", "sass_sm101"),
    ("sm_103", "sass_sm103"),
    ("sm_120", "sass_sm120"),
]


def _ghidra_dir() -> Path | None:
    val = os.environ.get("GHIDRA_INSTALL_DIR")
    return Path(val) if val else None


@pytest.fixture(scope="session")
def ghidra() -> Path:
    """Path to a Ghidra install; skip the suite if not configured."""
    g = _ghidra_dir()
    if g is None or not g.is_dir():
        pytest.skip("GHIDRA_INSTALL_DIR not set or not a directory")
    headless = g / "support" / "analyzeHeadless"
    if not headless.is_file():
        pytest.skip(f"analyzeHeadless not found at {headless}")
    return g


@pytest.fixture(scope="session")
def build_dir() -> Path:
    """Per-session build directory for generated cubins and result files."""
    d = REPO_ROOT / "build" / "synth"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _generate(slaspec: str, build_dir: Path) -> tuple[Path, Path]:
    cubin = build_dir / f"{slaspec}.cubin"
    manifest = build_dir / f"{slaspec}.json"
    result = subprocess.run(
        [
            sys.executable,
            str(GENERATOR),
            str(REPO_ROOT / "data" / "languages" / f"{slaspec}.slaspec"),
            str(cubin),
            str(manifest),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert cubin.exists(), f"generator did not produce {cubin}\n{result.stderr}"
    assert manifest.exists()
    return cubin, manifest


@pytest.mark.parametrize("variant,slaspec", VARIANTS, ids=[v for v, _ in VARIANTS])
def test_grammar_decodes_every_constructor(
    variant: str, slaspec: str, ghidra: Path, build_dir: Path
) -> None:
    """Every constructor in the grammar disassembles to its expected mnemonic.

    Volta+ grammars (sm_70 onward) previously xfailed here on a Sleigh
    `Scalar.<init> Bit length must be >= 1 and <= 64` exception triggered
    by direct `imm32` / `mem_offset` token-field references in
    constructor display lists. The fix wraps both fields in print-only
    sub-tables (`imm32_disp`, `mem_offset_disp` in sass_base.sinc) that
    export `*[const]:N` to clamp the parent instr128 token's 128-bit
    width before it leaks into addHandleObject — the same pattern the
    `cbuf_off` wrapper uses for the constant-buffer immediate.
    """
    cubin, manifest = _generate(slaspec, build_dir)
    result_file = build_dir / f"{variant}_result.json"
    if result_file.exists():
        result_file.unlink()

    # analyzeHeadless wants its own scratch project directory each run.
    with tempfile.TemporaryDirectory() as project:
        subprocess.run(
            [
                str(ghidra / "support" / "analyzeHeadless"),
                project,
                "T",
                "-import",
                str(cubin),
                "-loader",
                "CubinLoader",
                "-processor",
                f"SASS:LE:64:{variant}",
                "-cspec",
                "nvcc",
                "-scriptPath",
                str(SCRIPT_DIR),
                "-postScript",
                "VerifySynthCubin.java",
                str(manifest),
                str(result_file),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
        )

    assert result_file.exists(), (
        f"verifier did not produce {result_file}; the analyzeHeadless run "
        "probably failed before reaching the script — check the language is "
        "installed (rebuild and reinstall the extension)."
    )
    summary = json.loads(result_file.read_text())
    failures = summary.get("failures", [])
    assert summary["failed"] == 0, (
        f"{variant}: {summary['failed']} of {summary['total']} constructors "
        f"failed mnemonic check. First few:\n  " + "\n  ".join(failures[:5])
    )
    assert summary["passed"] == summary["total"]


@pytest.mark.parametrize("variant,slaspec", VARIANTS, ids=[v for v, _ in VARIANTS])
def test_generator_produces_nonempty_manifest(
    variant: str, slaspec: str, build_dir: Path
) -> None:
    """Sanity-check the parser before we incur the cost of running Ghidra."""
    cubin, manifest = _generate(slaspec, build_dir)
    payload = json.loads(manifest.read_text())
    assert payload["variant"] == variant
    assert payload["instructions"], (
        f"{variant}: parsed zero constructors from grammar — "
        "the .sinc parser regex is probably broken"
    )
    # Every entry must carry the four fields the verifier reads.
    for entry in payload["instructions"]:
        assert {"address", "expected", "opcode", "source"} <= set(entry)
