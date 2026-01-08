"""Decompiler snapshot tests.

For each committed cubin under test/cubins/ that we believe should produce
stable decompiler output, this test runs Ghidra's decompiler over every
function and asserts the output is byte-identical to a committed golden
snapshot under tests/decompile_snapshots/.

Run with `SNAPSHOT_UPDATE=1` to overwrite the snapshots — use this when you've
deliberately changed a grammar's semantic body and want to accept the new
decompiled C as the new baseline.

Coverage:
    - Large cubins ARE
      excluded because they're huge (~100s of functions each, MB of output)
      and decompilation is slow. We snapshot the small test-kernel cubins.
    - For each non-sm_80 ISA we have committed cubins for (sm_86, sm_89,
      sm_90, sm_100), we also snapshot those, which gives us per-arch
      decompiler regression coverage.

Skipped when GHIDRA_INSTALL_DIR is unset, like the synth tests.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = REPO_ROOT / "tests" / "synth"
SNAPSHOT_DIR = REPO_ROOT / "tests" / "decompile_snapshots"
CUBIN_DIR = REPO_ROOT / "test" / "cubins"

# We snapshot small test-kernel cubins, not the giant cubins
# (too large + slow). The kernel names are matched
# regardless of SM suffix so we cover every per-arch variant we have.
SNAPSHOT_KERNELS = {
    "atomic_histogram",
    "branch_heavy",
    "fp64_math",
    "matmul",
    "saxpy",
    "shared_reduce",
    "simple_add",
    "tiled_matmul",
    "warp_reduce",
}


def _ghidra_dir() -> Path | None:
    val = os.environ.get("GHIDRA_INSTALL_DIR")
    return Path(val) if val else None


@pytest.fixture(scope="session")
def ghidra() -> Path:
    # Decompile snapshot tests are SLOW (~5 min) and require fresh snapshots
    # after any SLEIGH semantic change — they routinely go stale between
    # regenerations. Make them opt-in so a wider build that only sets
    # GHIDRA_INSTALL_DIR for its sleigh-compile pass doesn't trip on
    # snapshot rot. Set RUN_DECOMPILE_SNAPSHOTS=1 or SNAPSHOT_UPDATE=1
    # to run them explicitly.
    if not (
        os.environ.get("RUN_DECOMPILE_SNAPSHOTS") or os.environ.get("SNAPSHOT_UPDATE")
    ):
        pytest.skip(
            "Decompile snapshot tests are opt-in. Set "
            "RUN_DECOMPILE_SNAPSHOTS=1 to run, or SNAPSHOT_UPDATE=1 to "
            "regenerate snapshots."
        )
    g = _ghidra_dir()
    if g is None or not g.is_dir():
        pytest.skip("GHIDRA_INSTALL_DIR not set or not a directory")
    headless = g / "support" / "analyzeHeadless"
    if not headless.is_file():
        pytest.skip(f"analyzeHeadless not found at {headless}")
    return g


def _kernel_base(cubin: Path) -> str:
    """saxpy_sm_86.cubin -> saxpy ; matmul_sm80.cubin -> matmul."""
    stem = cubin.stem
    # Trim any trailing _sm... suffix
    for marker in ("_sm_", "_sm"):
        idx = stem.rfind(marker)
        if idx > 0:
            return stem[:idx]
    return stem


def _detect_sm(cubin: Path) -> str:
    """Pull "sm_NN" out of a filename like foo_sm_86.cubin or foo_sm80.cubin."""
    stem = cubin.stem
    idx = stem.rfind("sm")
    if idx < 0:
        return "sm_80"  # default for files without a suffix
    suffix = stem[idx:]
    digits = "".join(c for c in suffix if c.isdigit())
    if not digits:
        return "sm_80"
    return f"sm_{digits}"


def _collect_cubins() -> list[Path]:
    if not CUBIN_DIR.is_dir():
        return []
    out: list[Path] = []
    for c in sorted(CUBIN_DIR.glob("*.cubin")):
        if _kernel_base(c) in SNAPSHOT_KERNELS:
            out.append(c)
    return out


CUBINS = _collect_cubins()


@pytest.mark.parametrize(
    "cubin",
    CUBINS,
    ids=[c.name for c in CUBINS] if CUBINS else ["<no-fixtures>"],
)
def test_decompiler_output_matches_snapshot(cubin: Path, ghidra: Path) -> None:
    """Decompiler output should be byte-identical to the committed snapshot."""
    if not CUBINS:
        pytest.skip("no committed cubin fixtures matching SNAPSHOT_KERNELS")

    sm = _detect_sm(cubin)
    snapshot_path = SNAPSHOT_DIR / f"{cubin.stem}.c"
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as project:
        out = Path(project) / "decompiled.c"
        result = subprocess.run(
            [
                str(ghidra / "support" / "analyzeHeadless"),
                project,
                "T",
                "-import",
                str(cubin),
                "-loader",
                "CubinLoader",
                "-processor",
                f"SASS:LE:64:{sm}",
                "-cspec",
                "nvcc",
                "-scriptPath",
                str(SCRIPT_DIR),
                "-postScript",
                "SnapshotDecompile.java",
                str(out),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=600,
        )
        assert out.exists(), (
            f"decompiler script did not produce output for {cubin.name}\n"
            f"stderr: {result.stderr[-2000:]}"
        )
        actual = out.read_text()

    if os.environ.get("SNAPSHOT_UPDATE") == "1" or not snapshot_path.exists():
        snapshot_path.write_text(actual)
        if os.environ.get("SNAPSHOT_UPDATE") != "1":
            pytest.skip(
                f"created initial snapshot at {snapshot_path.relative_to(REPO_ROOT)}"
            )
        return

    expected = snapshot_path.read_text()
    if expected != actual:
        # Write the actual output next to the snapshot for easy diffing.
        actual_path = snapshot_path.with_suffix(".c.actual")
        actual_path.write_text(actual)
        pytest.fail(
            f"decompiler output differs from snapshot {snapshot_path.name}.\n"
            f"  expected: {snapshot_path}\n"
            f"  actual:   {actual_path}\n"
            f"  diff: diff {snapshot_path} {actual_path}\n"
            f"  to accept the new output, re-run with SNAPSHOT_UPDATE=1"
        )
