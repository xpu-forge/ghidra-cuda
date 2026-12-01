"""Restrict root constructors to the scheduling-word values nvdisasm accepts.

usage: python3 sched_gate.py CLASSES.json OUT_TABLES.sinc FILE.sinc [FILE.sinc ...]

CLASSES.json maps "<opcode>/<bit 91>" (opcode = bits 0-11, e.g. "0x986/1")
to the values nvdisasm accepts for that opcode, found by probing
(sched_probe.py):
    y1  reuse values (bits 122-124) accepted with bit 109 set
    y0  reuse values accepted with bit 109 clear (stall count non-zero)
    wb  write-barrier values (bits 110-112)
    rb  read-barrier values (bits 113-115)

Every root constructor whose opcode is known (`pf_0_11=N` or `op_full=0xN`)
gets `& <table>` terms for the values its opcode refuses (a barrier that
must be 7 is written as `ctrl_wrtdb=7` / `ctrl_readb=7`); the tables are
written to OUT_TABLES.sinc (one constructor per accepted value).  Bit 91 is
taken from the constructor's own constraints; when they leave it open, the
union of the keys probed is used (a bit 91 value no probe word decodes
contributes nothing).
The reuse values accepted with bit 109 set depend on the kinds of the
instruction's operands, which can differ between forms of one opcode; they
are used only when the opcode accepts no reuse bit at all, or every value but
the two with bits 123 and 124 together (which no operand kind makes the
difference for).  Constructors already gated (`bws_` terms) are left alone, so re-running is
harmless.  pred_exec already enforces what every opcode shares (bit 109 set
needs a stall count of 1-11; reuse bits 123 and 124 together need bit 109).
"""

from __future__ import annotations

import json
import re
import sys

ALL8 = list(range(8))
Y0_ALL = [0, 1, 2, 3, 4, 5]

cls = json.load(open(sys.argv[1]))
out_tables = sys.argv[2]
files = sys.argv[3:]

ROOT = re.compile(r'(?:^|(?<=\} )):"[^{}]*?\bis\b(?P<pat>[^{}]*?)(?=\{)')
tables: dict[str, list[str]] = {}


def bit91(pat: str) -> int | None:
    for a, b, v in re.findall(r"\bpf_(\d+)_(\d+)=(\d+)\b", pat):
        a, b, v = int(a), int(b), int(v)
        if a <= 91 <= b:
            return (v >> (91 - a)) & 1
    m = re.search(r"\bbwx_b91=(\d)\b", pat)
    return int(m.group(1)) if m else None


def opcodes(pat: str) -> list[int] | None:
    """The opcodes (bits 0-11) a pattern admits; None when more than 8."""
    m = re.search(r"\bop_full=(0x[0-9a-fA-F]+)\b", pat)
    if m:
        return [int(m.group(1), 16)]
    fixed, val = 0, 0
    for a, b, v in re.findall(r"\bpf_(\d+)_(\d+)=(\d+)\b", pat):
        a, b, v = int(a), int(b), int(v)
        if b <= 11:
            fixed |= ((1 << (b - a + 1)) - 1) << a
            val |= v << a
    free = [i for i in range(12) if not (fixed >> i) & 1]
    if len(free) > 3 or fixed == 0:
        return None
    out = []
    for k in range(1 << len(free)):
        o = val
        for j, i in enumerate(free):
            o |= ((k >> j) & 1) << i
        out.append(o)
    return out


def lookup(ops: list[int], b: int | None):
    keys = [f"{op:#x}/{x}" for op in ops for x in ([b] if b is not None else [0, 1])]
    keys = [k for k in keys if k in cls]
    if not keys:
        return None
    u = {
        f: sorted(set().union(*[set(cls[k][f]) for k in keys]))
        for f in ("y1", "y0", "wb", "rb")
    }
    return u


def terms(c) -> list[str]:
    t = []
    y1 = c["y1"] if c["y1"] in ([0], [0, 1, 2, 3, 4, 5]) else ALL8
    y0 = [v for v in c["y0"] if v in Y0_ALL]
    if y1 != ALL8 or y0 != Y0_ALL:
        name = (
            "bws_ru_" + "".join(str(v) for v in y1) + "_" + "".join(str(v) for v in y0)
        )
        if name not in tables:
            tables[name] = [
                f"{name}: is ctrl_yield=1 & bws_r24={v} {{ }}" for v in y1
            ] + [f"{name}: is ctrl_yield=0 & bws_r24={v} {{ }}" for v in y0]
        t.append(name)
    for f, fld in (("wb", "ctrl_wrtdb"), ("rb", "ctrl_readb")):
        if c[f] == [7]:
            t.append(f"{fld}=7")
        elif c[f] != ALL8:
            name = f"bws_{f}_" + "".join(str(v) for v in c[f])
            if name not in tables:
                tables[name] = [f"{name}: is bws_{f}={v} {{ }}" for v in c[f]]
            t.append(name)
    return t


n = 0
for fn in files:
    lines = open(fn).read().split("\n")
    for i, ln in enumerate(lines):
        if ':"' not in ln:
            continue

        def gate(m):
            global n
            pat = m.group("pat")
            if "bws_" in pat or "ctrl_wrtdb=7" in pat or "ctrl_readb=7" in pat:
                return m.group(0)
            op = opcodes(pat)
            if op is None:
                return m.group(0)
            c = lookup(op, bit91(pat))
            if c is None:
                return m.group(0)
            t = terms(c)
            if not t:
                return m.group(0)
            n += 1
            return m.group(0).rstrip() + " & " + " & ".join(t) + " "

        new = ROOT.sub(gate, ln)
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if (
            new == ln
            and ln.startswith(':"')
            and " is " in ln
            and "{" not in ln
            and nxt.startswith("{")
        ):
            m = re.match(r'(?P<all>:"[^{}]*?\bis\b(?P<pat>.*))$', ln)
            if m:
                new = gate(m).rstrip()
        lines[i] = new
    open(fn, "w").write("\n".join(lines))

with open(out_tables, "w") as f:
    f.write(
        "# Scheduling-word values refused by some opcodes (see tools/probe/sched_gate.py).\n"
        "# Generated: one constructor per accepted value.\n"
    )
    for name in sorted(tables):
        f.write("\n".join(tables[name]) + "\n")
print(n, "root constructors gated;", len(tables), "tables")
