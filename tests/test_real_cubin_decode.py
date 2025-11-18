"""End-to-end disassembly regression test against real (nvcc-emitted) cubins.

For each cubin in test/cubins/ that the baseline file lists, this test:
    1. Loads the cubin via CubinLoader under analyzeHeadless.
    2. Runs DumpUnknownArch.java to count UNKNOWN-mnemonic instructions.
    3. Asserts the count is <= the baseline's `unknown_max`. Stricter than the
       baseline triggers an assertion (regression). Looser than the baseline
       passes — to lock in the improvement, run with BASELINE_UPDATE=1 to
       overwrite the baseline file.

The Pascal/Volta/Turing cubins (sm_60/61/70/72/75) come from public MIT-licensed
upstream projects — see test/cubins/THIRD_PARTY_LICENSES.md for attribution.
The sm_80+ cubins are compiled in-house via test/cuda/compile_all.sh.

Skipped without GHIDRA_INSTALL_DIR.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = REPO_ROOT / "tests" / "synth"
CUBIN_DIR = REPO_ROOT / "test" / "cubins"
BASELINE_PATH = REPO_ROOT / "tests" / "decode_baseline.json"


def _load_baseline() -> dict:
    return json.loads(BASELINE_PATH.read_text())


def _ghidra_dir() -> Path | None:
    val = os.environ.get("GHIDRA_INSTALL_DIR")
    return Path(val) if val else None


@pytest.fixture(scope="session")
def ghidra() -> Path:
    g = _ghidra_dir()
    if g is None or not g.is_dir():
        pytest.skip("GHIDRA_INSTALL_DIR not set or not a directory")
    headless = g / "support" / "analyzeHeadless"
    if not headless.is_file():
        pytest.skip(f"analyzeHeadless not found at {headless}")
    return g


def _baseline_entries() -> list[tuple[str, dict]]:
    """All baseline-listed cubins that exist on disk, sorted for determinism."""
    baseline = _load_baseline()["cubins"]
    out: list[tuple[str, dict]] = []
    for name, spec in sorted(baseline.items()):
        cubin = CUBIN_DIR / name
        if cubin.exists():
            out.append((name, spec))
    return out


_UNKNOWN_LINE_RE = re.compile(r"Total:\s+(\d+)\s+instructions,\s+(\d+)\s+UNKNOWN")


@pytest.mark.parametrize(
    "cubin_name,spec",
    _baseline_entries() or [("<no-fixtures>", {})],
    ids=lambda x: x if isinstance(x, str) else "spec",
)
def test_real_cubin_decode_no_regression(
    cubin_name: str, spec: dict, ghidra: Path, tmp_path: Path
) -> None:
    """Real cubin disassembly should not regress past the baseline UNKNOWN count."""
    if cubin_name == "<no-fixtures>":
        pytest.skip("no real-cubin fixtures listed in decode_baseline.json")

    cubin = CUBIN_DIR / cubin_name
    sm = spec["sm"]
    out_file = tmp_path / "unknown.txt"

    with tempfile.TemporaryDirectory() as project:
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
                "DumpUnknownArch.java",
                str(out_file),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=600,
        )
    if not out_file.exists():
        pytest.fail(
            f"DumpUnknownArch did not produce output for {cubin_name}\n"
            f"stderr tail: {result.stderr[-1500:]}"
        )

    text = out_file.read_text()
    m = _UNKNOWN_LINE_RE.search(text)
    assert m, f"unparseable DumpUnknownArch output for {cubin_name}:\n{text[:500]}"
    total = int(m.group(1))
    unknown = int(m.group(2))

    # Updating the baseline if requested
    if os.environ.get("BASELINE_UPDATE") == "1":
        baseline = _load_baseline()
        baseline["cubins"][cubin_name]["total"] = total
        baseline["cubins"][cubin_name]["unknown_max"] = unknown
        BASELINE_PATH.write_text(json.dumps(baseline, indent=2) + "\n")
        return

    max_allowed = spec["unknown_max"]
    assert unknown <= max_allowed, (
        f"{cubin_name}: {unknown} UNKNOWN (baseline allowed {max_allowed}) "
        f"out of {total} total — grammar regression. Tail of dump:\n"
        f"{text[-800:]}"
    )

    # If we're notably better than the baseline, surface it (informational).
    if unknown < max_allowed:
        print(
            f"  improvement: {cubin_name} now {unknown} UNKNOWN "
            f"(baseline {max_allowed}). Run BASELINE_UPDATE=1 pytest "
            f"to lock in."
        )
