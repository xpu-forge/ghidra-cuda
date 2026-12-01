"""Remove generated root constructors of given opcodes from generated .sinc files.

usage: python3 drop_roots.py OPCODE[,OPCODE...] [--if CONSTRAINT] FILE.sinc [FILE.sinc ...]

OPCODE is the value of bits 0-11 (e.g. 0x306).  A root constructor is
`:"MNEMONIC"... is ... & pf_0_11=N & ... { ... }`; it is dropped when N is one
of the opcodes.  Used where a hand-written family in another file decodes the
whole opcode.
"""

import re
import sys

ops = {int(x, 0) for x in sys.argv[1].split(",")}
args = sys.argv[2:]
cond = None
if args and args[0] == "--if":
    cond, args = args[1], args[2:]
ROOT = re.compile(r'(^|(?<=\} )):"[^{}]*?\bis\b(?P<pat>[^{}]*?)\{[^{}]*\}')

for fn in args:
    lines = open(fn).read().split("\n")
    n = 0

    def drop(m):
        global n
        k = re.search(r"\bpf_0_11=(\d+)\b", m.group("pat"))
        if (
            k
            and int(k.group(1)) in ops
            and (
                cond is None
                or re.search(r"\b" + re.escape(cond) + r"\b", m.group("pat"))
            )
        ):
            n += 1
            return ""
        return m.group(0)

    lines = [ROOT.sub(drop, ln).rstrip() if ':"' in ln else ln for ln in lines]
    open(fn, "w").write("\n".join(lines))
    print(fn, n, "root constructors dropped")
