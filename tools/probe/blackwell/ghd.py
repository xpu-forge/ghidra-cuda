"""Run a Ghidra language over raw words; one rendering per word."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import config
import nv

ROOT = Path(__file__).resolve().parent
GHIDRA = config.GHIDRA
SCRIPTS = ROOT / "ghidra_scripts"


def disasm(lang: str, arch: int, words: list[int]) -> list[str]:
    b, addrs = nv._layout(arch, words)
    with tempfile.TemporaryDirectory(dir=nv.TMP) as d:
        p = Path(d) / "w.bin"
        p.write_bytes(b)
        out = Path(d) / "out.txt"
        addr_file = Path(d) / "addrs.txt"
        addr_file.write_text("\n".join(str(a) for a in addrs))
        cmd = [
            str(GHIDRA / "support" / "analyzeHeadless"),
            d,
            "p",
            "-import",
            str(p),
            "-processor",
            lang,
            "-loader",
            "BinaryLoader",
            "-noanalysis",
            "-scriptPath",
            str(SCRIPTS),
            "-postScript",
            "AddrDis.java",
            str(addr_file),
            str(out),
            "-deleteProject",
        ]
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=dict(os.environ, _JAVA_OPTIONS="-Djava.awt.headless=true"),
        )
        if not out.exists():
            raise RuntimeError(r.stdout[-3000:] + r.stderr[-2000:])
        lines = out.read_text().splitlines()
    return [ln.split("\t", 1)[1] if "\t" in ln else "" for ln in lines]
