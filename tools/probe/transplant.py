"""Carry the hand-written grammar's p-code onto generated constructors.

For a generated form, sample words are decoded by the hand-written language.
Where its rendering is exact against nvdisasm, the root constructor Ghidra
used is the semantic source: its body is copied unchanged, and the
hand-written symbols it reads are added to the generated constructor's
pattern, so the semantics are exactly the hand-written ones while the
display stays the generated one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

HDR = re.compile(r"^:(.*?)\s+is\s+(.*)$", re.S)


@dataclass
class HwCtor:
    file: str
    line: int
    display: str
    pattern: str
    body: str
    operands: list[list[str]]  # symbols per displayed operand


def _symbols(s: str) -> list[str]:
    s = re.sub(r'"[^"]*"', " ", s)
    return [t for t in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", s)]


def parse_file(path: Path) -> dict[int, HwCtor]:
    """Root constructors (lines starting with ':') keyed by line number."""
    lines = path.read_text(errors="replace").splitlines()
    out = {}
    i = 0
    while i < len(lines):
        if lines[i].startswith(":"):
            start = i
            buf = []
            depth = 0
            seen_brace = False
            while i < len(lines):
                ln = re.sub(r"#.*$", "", lines[i])
                buf.append(ln)
                depth += ln.count("{") - ln.count("}")
                if "{" in ln:
                    seen_brace = True
                i += 1
                if seen_brace and depth == 0:
                    break
            text = "\n".join(buf)
            head, _, rest = text.partition("{")
            body = rest.rsplit("}", 1)[0]
            m = HDR.match(head.strip())
            if not m:
                continue
            disp, pat = m.group(1), m.group(2)
            mn, _, ops = disp.strip().partition(" ")
            opers = _split_top(ops)
            out[start + 1] = HwCtor(
                path.name, start + 1, disp, pat, body, [_symbols(o) for o in opers]
            )
        else:
            i += 1
    return out


def _split_top(s: str) -> list[str]:
    out, cur, depth = [], "", 0
    for ch in s:
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


class Library:
    def __init__(self, langdir: Path, files: list[str]):
        self.by_loc: dict[str, HwCtor] = {}
        for f in files:
            for ln, c in parse_file(langdir / f).items():
                self.by_loc[f"{f}:{ln}"] = c

    def rebind(self, loc: str, optabs: list[str]) -> tuple[str, list[str]] | None:
        """The hand-written body, unchanged, plus the hand-written symbols it
        needs, which join the generated constructor's pattern (they are
        operands there that nothing displays).  The body reads the hand-written
        operand sub-tables, not the generated ones: those carry semantics the
        display does not show (a 64-bit register pair behind `R18.64`, the
        negation in `!P0`), and they decode the same words exactly."""
        c = self.by_loc.get(loc)
        if c is None:
            return None
        body = c.body
        used = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body))
        pat_syms = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", c.pattern))
        disp_syms = {s_ for syms in c.operands for s_ in syms}
        disp_syms |= set(_symbols(c.display))
        extra = sorted((used & (pat_syms | disp_syms)) - {"pred_exec", "build"})
        return body, extra
