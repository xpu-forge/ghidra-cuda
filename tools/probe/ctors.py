"""Which constructor (file:line, plus sub-constructors) Ghidra used per word."""

import os
import tempfile
from pathlib import Path

import ghd
import nv


def ctors(lang, arch, words, chunk=None):
    """(rendering, [constructor location, ...]) per word.  With chunk, the
    words go to concurrent Ghidra processes (PROBE_GHIDRA_JOBS at a time),
    each laying its chunk out from address 0: renderings of PC-relative
    operands then differ from one whole run, the locations do not."""
    if chunk and len(words) > chunk:
        from concurrent.futures import ThreadPoolExecutor

        parts = [words[i : i + chunk] for i in range(0, len(words), chunk)]
        jobs = int(os.environ.get("PROBE_GHIDRA_JOBS", "4"))
        with ThreadPoolExecutor(max(1, min(jobs, len(parts)))) as ex:
            return [
                r
                for part in ex.map(lambda ws: ctors(lang, arch, ws), parts)
                for r in part
            ]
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
        r = ghd.headless(cmd, d, out)
        if not out.exists():
            why = [
                ln
                for ln in (r.stdout + r.stderr).splitlines()
                if "ERROR" in ln or "Exception" in ln or "rror:" in ln
            ]
            raise RuntimeError("\n".join(why[:20])[:4000] or r.stdout[-2000:])
        res = []
        for ln in out.read_text().splitlines():
            t = ln.split("\t", 1)[1]
            if "\u0001" in t:
                txt, loc = t.split("\u0001", 1)
                res.append((txt, loc.split()))
            else:
                res.append((t, []))
        return res
