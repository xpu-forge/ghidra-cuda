"""Which constructor (file:line, plus sub-constructors) Ghidra used per word."""

import os
import subprocess
import tempfile
from pathlib import Path

import ghd
import nv


def ctors(lang, arch, words):
    if not words:
        return []
    b, addrs = nv._layout(arch, words)
    with tempfile.TemporaryDirectory(dir=nv.TMP) as d:
        p = Path(d) / "w.bin"
        p.write_bytes(b)
        out = Path(d) / "o.txt"
        af = Path(d) / "a.txt"
        af.write_text("\n".join(map(str, addrs)))
        cmd = [
            str(ghd.GHIDRA / "support" / "analyzeHeadless"),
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
            str(ghd.SCRIPTS),
            "-postScript",
            "CtorAt.java",
            str(af),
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
            raise RuntimeError(r.stdout[-2000:])
        res = []
        for ln in out.read_text().splitlines():
            t = ln.split("\t", 1)[1]
            if "\u0001" in t:
                txt, loc = t.split("\u0001", 1)
                res.append((txt, loc.split()))
            else:
                res.append((t, []))
        return res


def pcode(lang, arch, words):
    """Per word: (rendering, root constructor file:line, fall-through
    address, p-code as PcodeAt.java prints it)."""
    if not words:
        return []
    b, addrs = nv._layout(arch, words)
    with tempfile.TemporaryDirectory(dir=nv.TMP) as d:
        p = Path(d) / "w.bin"
        p.write_bytes(b)
        out = Path(d) / "o.txt"
        af = Path(d) / "a.txt"
        af.write_text("\n".join(map(str, addrs)))
        cmd = [
            str(ghd.GHIDRA / "support" / "analyzeHeadless"),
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
            str(ghd.SCRIPTS),
            "-postScript",
            "PcodeAt.java",
            str(af),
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
            raise RuntimeError(r.stdout[-2000:])
        res = []
        for ln in out.read_text().splitlines():
            parts = ln.split("\t", 1)[1].split("\u0001")
            if len(parts) < 4:
                res.append((parts[0], "", 0, ""))
                continue
            a, n = parts[2].split(":")
            res.append((parts[0], parts[1], int(a, 16) + int(n), parts[3]))
        return res
