"""Regression test for the 'needs verification' SASS constructors.

The GAP_AUDIT.md (commit 5fdf562) flagged that 47 constructors carry a
'needs verification' comment in `data/languages/sass_{volta,turing,
hopper,blackwell}.sinc`, distributed across the Volta+ generations.
These are constructors where:

  * the mnemonic is correct (cross-referenced with NVIDIA PTX ISA docs
    and public RE notes), but
  * the bit-level encoding has not been diffed against `nvdisasm` output
    on real cubins for the matching SM.

Until those nvdisasm goldens land (a separate M-level production task —
see docs/GAP_AUDIT.md "Recommended next milestones"), this test
formalises the headline count so a silent regression (someone adds a new
unverified constructor without flagging it, or quietly verifies one
without removing the comment) shows up in CI.

If verified-vs-unverified counts shift, update the EXPECTED dict below
in the same PR that changes the .sinc files.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LANG_DIR = REPO_ROOT / "data" / "languages"

# Baseline from docs/GAP_AUDIT.md (commit 5fdf562).
# Tighten these (smaller numbers) as constructors get nvdisasm-validated
# and the "needs verification" comment is removed in the same edit.
EXPECTED = {
    "sass_volta.sinc": 3,
    "sass_turing.sinc": 2,
    "sass_hopper.sinc": 25,
    # 17 -> 16: F2FP.E2M1 at 0x344 was withdrawn rather than verified. The
    # oracle decodes 0x344 as CALL.REL.NOINC on every architecture and rejects
    # every F2FP-shaped word there; the real F2FP is 0x23E. See the withdrawal
    # note in sass_blackwell.sinc.
    "sass_blackwell.sinc": 16,
}


def _count_needs_verification(path: Path) -> int:
    text = path.read_text(errors="replace")
    return sum(1 for line in text.splitlines() if "needs verification" in line.lower())


def test_baseline_unverified_counts_match():
    """Per-file 'needs verification' count must match the GAP_AUDIT baseline.

    A test failure here means EITHER:
      (a) a new unverified constructor was added without updating the
          EXPECTED dict (good catch — bump the count in this file and
          document the source in your commit), OR
      (b) someone verified a constructor and removed its comment without
          decrementing EXPECTED (better catch — decrement EXPECTED here
          in the same commit that removed the marker).
    """
    actual = {}
    for name in EXPECTED:
        path = LANG_DIR / name
        assert path.exists(), f"Missing sinc file: {path}"
        actual[name] = _count_needs_verification(path)
    assert actual == EXPECTED, (
        f"'needs verification' counts diverge from GAP_AUDIT baseline:\n"
        f"  expected: {EXPECTED}\n"
        f"  actual:   {actual}\n"
        f"Update EXPECTED if the change is intentional (and the .sinc "
        f"comment status reflects real ground-truth state)."
    )


def test_total_unverified_is_audit_total():
    """Headline figure from GAP_AUDIT, less what has since been resolved.

    Started at 47. Now 46: F2FP.E2M1 at 0x344 was withdrawn rather than
    verified -- the oracle decodes 0x344 as CALL.REL.NOINC on every
    architecture, and the real F2FP is 0x23E.
    """
    total = sum(_count_needs_verification(LANG_DIR / name) for name in EXPECTED)
    assert total == 46, (
        f"Total 'needs verification' count is {total}, not the 46 expected. "
        f"If this is intentional, update both docs/GAP_AUDIT.md and EXPECTED "
        f"in this file."
    )


def test_no_unverified_in_pascal_or_ampere_layers():
    """Per the audit, only Volta+ has unverified ctors. The mainline
    sm_60-86 .sinc files should be clean."""
    clean_files = [
        "sass_base.sinc",
        "sass_int.sinc",
        "sass_float.sinc",
        "sass_memory.sinc",
        "sass_control.sinc",
        "sass_misc.sinc",
        "sass_pascal.sinc",
    ]
    for name in clean_files:
        path = LANG_DIR / name
        if not path.exists():
            continue
        n = _count_needs_verification(path)
        assert n == 0, (
            f"Unexpected 'needs verification' comment in {name} (n={n}). "
            f"Pascal + the shared layers were not flagged by the audit."
        )
