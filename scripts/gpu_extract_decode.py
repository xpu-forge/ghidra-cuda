#!/usr/bin/env python3
"""Round trip: gpu-extract pulls the cubins out, ghidra-cuda decodes them.

    gpu_extract_decode.py --ghidra /opt/ghidra --work DIR INPUT...

Every NVIDIA ELF blob gpu-extract finds in the inputs is written out and
imported with CubinLoader, with no -processor, so the loader picks the grammar
from the cubin's own e_flags. Each fatbin input is also imported whole with
FatbinLoader. A blob fails the check when:

* the loader picks a language other than the one gpu-extract's target_arch
  names (sm_90a -> sm_90, sm_100a -> sm_100), or opens an architecture it must
  refuse (sm_107);
* any instruction is UNKNOWN, or Ghidra left an error bookmark (disassembly
  stopped on a word no constructor matches);
* it has executable code and nothing decoded.

A fatbin must open as its highest supported architecture.

Needs gpu-extract importable (pip install it) and scripts/DecodeCheck.java.
"""

from __future__ import annotations

import argparse
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import gpu_extract

try:  # gpu-extract logs every container entry at DEBUG; keep the report readable
    from loguru import logger

    logger.disable("gpu_extract")
except ImportError:
    pass

HERE = Path(__file__).resolve().parent
# Architectures CUDA emits that no grammar reads; the loaders must refuse them.
REFUSED = {"sm_107"}
SUPPORTED = {
    "sm_60",
    "sm_61",
    "sm_62",
    "sm_70",
    "sm_72",
    "sm_75",
    "sm_80",
    "sm_86",
    "sm_87",
    "sm_88",
    "sm_89",
    "sm_90",
    "sm_100",
    "sm_101",
    "sm_103",
    "sm_110",
    "sm_120",
    "sm_121",
}


def base_arch(target: str) -> str:
    """sm_90a -> sm_90, sm_100f -> sm_100."""
    m = re.fullmatch(r"(sm_\d+)[af]?", target)
    return m.group(1) if m else target


def has_code(elf: bytes) -> bool:
    """True when an ELF64 has a non-empty SHF_EXECINSTR section."""
    (shoff,) = struct.unpack_from("<Q", elf, 0x28)
    shentsize, shnum = struct.unpack_from("<HH", elf, 0x3A)
    for i in range(shnum):
        off = shoff + i * shentsize
        (flags,) = struct.unpack_from("<Q", elf, off + 8)
        (size,) = struct.unpack_from("<Q", elf, off + 32)
        if flags & 0x4 and size:
            return True
    return False


def headless(
    ghidra: Path, work: Path, tag: str, src: Path, loader: str
) -> dict[str, list[str]]:
    out = work / f"{tag}.txt"
    out.unlink(missing_ok=True)
    proj = work / f"proj_{tag}"
    proj.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, DECODE_CHECK_OUT=str(out))
    log = work / f"{tag}.log"
    with log.open("w") as fh:
        subprocess.run(
            [
                str(ghidra / "support" / "analyzeHeadless"),
                str(proj),
                "P",
                "-import",
                str(src),
                "-recursive",
                "-loader",
                loader,
                "-scriptPath",
                str(HERE),
                "-postScript",
                "DecodeCheck.java",
                "-deleteProject",
            ],
            env=env,
            stdout=fh,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=7200,
        )
    rows: dict[str, list[str]] = {}
    if out.exists():
        for line in out.read_text().splitlines():
            name, *rest = line.split("|")
            rows[name] = rest
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ghidra", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("inputs", nargs="+", type=Path)
    a = ap.parse_args()
    cub = a.work / "cubins"
    fat = a.work / "fatbins"
    cub.mkdir(parents=True, exist_ok=True)
    fat.mkdir(parents=True, exist_ok=True)

    want: dict[str, tuple[str | None, bool]] = (
        {}
    )  # cubin file -> (language or None, has code)
    fat_want: dict[str, str] = {}
    seen: set[str] = set()
    for src in a.inputs:
        arches: list[str] = []
        for b in gpu_extract.extract_blobs(src):
            if b.vendor.lower() != "nvidia" or b.raw_bytes[:4] != b"\x7fELF":
                continue
            arch = base_arch(b.target_arch)
            arches.append(arch)
            if b.blob_id in seen:
                continue
            seen.add(b.blob_id)
            if arch not in SUPPORTED | REFUSED:
                print(
                    f"FAIL: {src.name}: gpu-extract reported {b.target_arch!r}, "
                    "which this check does not know"
                )
                return 1
            name = f"{re.sub(r'[^A-Za-z0-9]+', '_', src.stem)}_{b.blob_id[:8]}_{arch}.cubin"
            (cub / name).write_bytes(b.raw_bytes)
            lang = None if arch in REFUSED else f"SASS:LE:64:{arch}"
            want[name] = (lang, has_code(b.raw_bytes))
        if src.suffix == ".fatbin":
            ok = sorted(
                (a2 for a2 in arches if a2 in SUPPORTED), key=lambda s: int(s[3:])
            )
            if ok:
                (fat / src.name).write_bytes(src.read_bytes())
                fat_want[src.name] = f"SASS:LE:64:{ok[-1]}"

    got = headless(a.ghidra, a.work, "cubins", cub, "CubinLoader")
    fgot = (
        headless(a.ghidra, a.work, "fatbins", fat, "FatbinLoader") if fat_want else {}
    )

    fails = 0
    for name, (lang, code) in sorted(want.items()):
        row = got.get(name)
        if lang is None:
            verdict = (
                "OK (refused)"
                if row is None
                else f"FAIL: opened as {row[0]}, must be refused"
            )
        elif row is None:
            verdict = "FAIL: not imported"
        else:
            glang, total, unk, err = row[0], int(row[1]), int(row[2]), int(row[3])
            if glang != lang:
                verdict = f"FAIL: opened as {glang}, expected {lang}"
            elif unk or err:
                verdict = f"FAIL: {unk} UNKNOWN, {err} decode errors"
            elif code and total == 0:
                verdict = "FAIL: has code, decoded nothing"
            else:
                verdict = (
                    f"OK ({total} instructions)" if code else "OK (no code section)"
                )
        fails += verdict.startswith("FAIL")
        print(f"{name:52s} {verdict}")
    for name, lang in sorted(fat_want.items()):
        row = fgot.get(name)
        verdict = (
            "OK"
            if row and row[0] == lang
            else f"FAIL: opened as {row[0] if row else None}, expected {lang}"
        )
        fails += verdict.startswith("FAIL")
        print(f"{name:52s} fatbin -> {lang}: {verdict}")
    print(f"{len(want)} cubins, {len(fat_want)} fatbins, {fails} failing")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
