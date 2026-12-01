"""Gate the printed operand-reuse hints on the yield bit (bit 109).

usage: python3 reuse_gate.py FILE.sinc [FILE.sinc ...]     (rewrites in place)

On sm_100 and later, nvdisasm prints an operand's `.reuse` suffix (bits
122-124) only when bit 109 is set; with bit 109 clear the same bits are
accepted but print nothing.  Every generated sub-table constructor that prints
a reuse suffix is split in two: the original, restricted to bit 109 set, and a
copy without the suffix, restricted to bit 109 clear.  A wrapper over a reuse
field with attached names (`pt_x: pf_122_122_n.. is pf_122_122_n.. { }`) gets
the same split.  Sub-tables stay total, so no word stops decoding.

Running it twice is harmless: constructors already gated are left alone.
"""

from __future__ import annotations

import re
import sys

YIELD = "ctrl_yield"
CTOR = re.compile(
    r"(?P<name>\b[A-Za-z_][A-Za-z0-9_]*):(?P<disp>[^{}]*?)\bis\b(?P<pat>[^{}]*?)\{(?P<body>[^{}]*)\}"
)
REUSE_BIT = re.compile(r"\bpf_12[234]_12[234]=1\b")
REUSE_FIELD = re.compile(r"\bpf_12[234]_12[234]_n[0-9a-f]+\b")


def strip_reuse(disp: str) -> str:
    def lit(m):
        s = m.group(1).replace(".reuse", "").replace("reuse.", "")
        return f'"{s}"' if s else ""

    d = re.sub(r'"([^"]*)"', lit, disp)
    d = re.sub(r"\^\s*\^", "^", d)
    d = re.sub(r"^\s*\^", " ", d)
    d = re.sub(r"\^\s*$", " ", d)
    return d


def gate(m: re.Match) -> str:
    name, disp, pat, body = m.group("name", "disp", "pat", "body")
    if YIELD in pat:
        return m.group(0)
    lits = re.findall(r'"([^"]*)"', disp)
    if any("reuse" in s for s in lits) and REUSE_BIT.search(pat):
        p = pat.rstrip()
        on = f"{name}:{disp}is{p} & {YIELD}=1 {{{body}}}"
        off = f"{name}:{strip_reuse(disp)}is{p} & {YIELD}=0 {{{body}}}"
        return on + " " + off
    f = REUSE_FIELD.search(disp)
    if (
        f
        and disp.strip() == f.group(0)
        and pat.strip() == f.group(0)
        and not body.strip()
    ):
        on = f"{name}:{disp}is{pat.rstrip()} & {YIELD}=1 {{{body}}}"
        off = f"{name}: is {YIELD}=0 {{ }}"
        return on + " " + off
    return m.group(0)


def main() -> None:
    for fn in sys.argv[1:]:
        src = open(fn).read()
        out = []
        n = 0
        for line in src.split("\n"):
            if (
                "reuse" in line or REUSE_FIELD.search(line)
            ) and not line.lstrip().startswith("#"):
                new = CTOR.sub(gate, line)
                n += new != line
                line = new
            out.append(line)
        open(fn, "w").write("\n".join(out))
        print(fn, n, "lines gated")


if __name__ == "__main__":
    main()
