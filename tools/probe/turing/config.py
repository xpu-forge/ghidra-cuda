"""Where the probe keeps its working state.

PROBE_WORK must name a directory holding:
  seeds/sm_<arch>.jsonl   seed words to probe, one JSON object per line with
                          "lo"/"hi" (the instruction word) and "cls" (any label
                          grouping words of one form) and optionally "compute"
  ghidra/                 a private Ghidra install whose ghidra-cuda extension
                          is where generated grammars are compiled and scored
  cache/, tmp/            created on demand
PROBE_NVDISASM names the nvdisasm used as the oracle (default: on PATH).
"""

import os
from pathlib import Path


def wanted(rec: dict) -> bool:
    """Seed records to probe and score.  Words marked "compute": false
    (graphics-only instructions) are included unless PROBE_COMPUTE_ONLY is
    set: nvdisasm decodes them all the same."""
    return rec.get("compute", True) or not os.environ.get("PROBE_COMPUTE_ONLY")


WORK = Path(os.environ.get("PROBE_WORK", Path(__file__).resolve().parent / "work"))
SEEDS = WORK / "seeds"
GHIDRA = WORK / "ghidra"
CACHE = WORK / "cache"
TMP = WORK / "tmp"
NVDISASM = os.environ.get("PROBE_NVDISASM", "nvdisasm")
CORPUS = Path(
    os.environ.get(
        "PROBE_CORPUS", Path(__file__).resolve().parents[3] / "test" / "cubins"
    )
)
