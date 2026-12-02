"""Restrict root constructors to the scheduling-word values nvdisasm accepts.

usage: python3 sched_gate.py [--wb-table OP[,OP...]=TABLE] [--extra OP[,OP...]=TABLE] CLASSES.json OUT_TABLES.sinc FILE.sinc [...]

CLASSES.json maps "<opcode>/<bit 91>" (opcode = bits 0-11, e.g. "0x986/1")
to the values nvdisasm accepts for that opcode, found by probing
(sched_probe.py):
    y1  reuse values (bits 122-124) accepted with bit 109 set
    y0  reuse values accepted with bit 109 clear (stall count non-zero)
    wb  write-barrier values (bits 110-112)
    rb  read-barrier values (bits 113-115)

Every root constructor whose opcode is known (`pf_0_11=N` or `op_full=0xN`)
gets terms for the values its opcode refuses: a barrier that must be 7 as
`ctrl_wrtdb=7` / `ctrl_readb=7` in the pattern itself, the accepted reuse
values (and other barrier sets) as tables written to OUT_TABLES.sinc, one
constructor per accepted value.  Every root of an opcode gets the same
tables, so a root that refuses a word leaves no other root of the opcode
that would have taken it.  Bit 91 is
taken from the constructor's own constraints; when they leave it open, the
union of the keys probed is used (a bit 91 value no probe word decodes
contributes nothing).
The reuse values accepted with bit 109 set depend on the kinds of the
instruction's operands, which can differ between forms of one opcode; the
set used is the union over the forms probed, so a value is refused only when
no form of the opcode takes it.  Constructors already gated (`bws_` terms) are left alone, so re-running is
harmless.  --wb-table names a hand-written table (sass_fix_bw_pre.sinc) that replaces
the write-barrier term for the opcodes given (bits 0-11, e.g. 0x98f,0xd8f):
for opcodes whose forms differ in the barrier values they accept, so that the
union over the forms cannot stand for any one of them.  --extra adds a
hand-written table to every root of the opcodes given, on top of the terms
above (a form-dependent restriction the per-opcode union cannot express).
pred_exec already enforces what every opcode shares (bit 109 set
needs a stall count of 1-11; reuse bits 123 and 124 together need bit 109).
"""

from __future__ import annotations

import json
import re
import sys

ALL8 = list(range(8))
Y0_ALL = [0, 1, 2, 3, 4, 5]

WBT: dict[int, str] = {}
EXTRA: dict[int, str] = {}
while sys.argv[1] in ("--wb-table", "--extra"):
    ops, name = sys.argv[2].split("=")
    for o in ops.split(","):
        (WBT if sys.argv[1] == "--wb-table" else EXTRA)[int(o, 16)] = name
    del sys.argv[1:3]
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


def terms(c, wbt: str | None = None) -> list[str]:
    t = []
    if wbt:
        c = dict(c, wb=ALL8)
        t.append(wbt)
    y1 = c["y1"]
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
            if (
                "bws_r24" in pat
                or "bws_" in pat
                or "ctrl_wrtdb=7" in pat
                or "ctrl_readb=7" in pat
            ):
                return m.group(0)
            op = opcodes(pat)
            if op is None:
                return m.group(0)
            c = lookup(op, bit91(pat))
            if c is None:
                return m.group(0)
            wbts = {WBT.get(o) for o in op}
            t = terms(c, wbts.pop() if len(wbts) == 1 else None)
            ext = {EXTRA.get(o) for o in op}
            if len(ext) == 1 and None not in ext:
                t.append(ext.pop())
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
