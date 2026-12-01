"""Let pinned operand-reuse bits (122-124) take any value while bit 109 is clear.

usage: python3 reuse_unpin.py TABLES.sinc FILE.sinc [FILE.sinc ...]   (rewrites FILE in place)

A generated root probed from a seed with no reuse hint records bits 122-124
as fixed at zero, so the same instruction with a hint is not decoded at all.
With bit 109 clear nvdisasm prints no hint and accepts the bits (which values
an opcode accepts is decided by pred_exec and the scheduling-word gate,
sched_gate.py); with bit 109 set the hint is printed or refused depending on
the operand, so there the pin stays.  Each pin `pf_A_B=0` (A, B in 122-124)
becomes a table `bwr_A_B` accepting zero, or anything with bit 109 clear;
the tables are written to TABLES.sinc.
"""

import re
import sys

ROOT = re.compile(r'(?:^|(?<=\} )):"[^{}]*?\bis\b(?P<pat>[^{}]*?)(?=\{)')
PIN = re.compile(r"\bpf_(12[234])_(12[234])=0\b")
used = set()

for fn in sys.argv[2:]:
    lines = open(fn).read().split("\n")
    n = 0
    for i, ln in enumerate(lines):
        if ':"' not in ln or "pf_12" not in ln:
            continue

        def fix(m):
            global n

            def sub(p):
                used.add((p.group(1), p.group(2)))
                return f"bwr_{p.group(1)}_{p.group(2)}"

            new = PIN.sub(sub, m.group(0))
            n += new != m.group(0)
            return new

        lines[i] = ROOT.sub(fix, ln)
    open(fn, "w").write("\n".join(lines))
    print(fn, n, "root constructors relaxed")

with open(sys.argv[1], "w") as f:
    f.write(
        "# Operand-reuse bits a generated root pins to zero: zero, or any value while\n"
        "# bit 109 is clear (see tools/probe/reuse_unpin.py).\n"
    )
    for a, b in [
        ("122", "122"),
        ("123", "123"),
        ("124", "124"),
        ("122", "123"),
        ("123", "124"),
        ("122", "124"),
    ]:
        f.write(
            f"bwr_{a}_{b}: is bwr_f{a}_{b}=0 {{ }}\nbwr_{a}_{b}: is ctrl_yield=0 & bwr_f{a}_{b} {{ }}\n"
        )
