"""Carry the hand-written grammar's p-code onto generated constructors.

For a generated form, sample words are decoded by the hand-written language.
Where its rendering is exact against nvdisasm, the root constructor Ghidra
used is the semantic source: its body is copied, with each displayed operand
symbol rebound to the generated operand sub-table at the same position.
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


SUBTABLE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:", re.M)


class Library:
    def __init__(self, langdir: Path, files: list[str]):
        self.by_loc: dict[str, HwCtor] = {}
        self.subtables: set[str] = set()
        for f in files:
            for ln, c in parse_file(langdir / f).items():
                self.by_loc[f"{f}:{ln}"] = c
        for f in list(files) + ["sass_base.sinc", "sass_pascal_base.sinc"]:
            if (langdir / f).exists():
                self.subtables |= set(
                    SUBTABLE.findall((langdir / f).read_text(errors="replace"))
                )

    def rebind(
        self, loc: str, optabs: list[str], keep_hw: bool = False
    ) -> tuple[str, list[str]] | None:
        """Body with displayed operand symbols renamed; plus extra pattern
        symbols the body needs.  None if operand counts disagree.

        keep_hw: an operand the hand-written constructor reads through a
        sub-table of its own (a 64-bit register pair, a byte of a register)
        keeps that sub-table, as a pattern symbol over the same bits, so the
        body reads the operand the way it was written for."""
        c = self.by_loc.get(loc)
        if c is None:
            return None
        if len(c.operands) != len(optabs):
            return None
        ren = {}
        for syms, t in zip(c.operands, optabs):
            if not syms:
                continue
            if keep_hw and all(s_ in self.subtables for s_ in syms):
                continue
            # the operand's principal symbol is its last one (prefix tables come first: p3a_cpredc^rs1)
            ren[syms[-1]] = t
            for s_ in syms[:-1]:
                ren.setdefault(s_, None)
        body = c.body
        for a, b in sorted(ren.items(), key=lambda kv: -len(kv[0])):
            if b is not None:
                body = re.sub(
                    rf"(?<![A-Za-z0-9_]){re.escape(a)}(?![A-Za-z0-9_])", b, body
                )
        # symbols still referenced that are not displayed: they must come with the pattern
        used = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body))
        pat_syms = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", c.pattern))
        extra = sorted((used & pat_syms) - set(ren) - {"pred_exec", "build"})
        dropped = [
            s_
            for s_, b in ren.items()
            if b is None
            and re.search(rf"(?<![A-Za-z0-9_]){re.escape(s_)}(?![A-Za-z0-9_])", body)
        ]
        if dropped:
            return None
        return body, extra
