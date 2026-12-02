"""Guard hand-written constructors that reference given sub-tables.

usage: python3 guard_tables.py DEFINE TABLE[,TABLE...] FILE.sinc [FILE.sinc ...]

Every constructor (root or sub-table) whose pattern names one of the tables
is wrapped in `@ifndef DEFINE` ... `@endif`.  A sub-table left with no
constructor outside such guards joins the set, and the files are scanned
again until nothing changes.  Constructors already guarded are left alone.
"""

import re
import sys

define, tables, files = sys.argv[1], set(sys.argv[2].split(",")), sys.argv[3:]
HEAD = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)?:")


def ctors(lines):
    """(start, end, table, pattern) of each constructor that starts a line."""
    i = 0
    out = []
    while i < len(lines):
        m = HEAD.match(lines[i])
        if m and " is " in lines[i] or (m and lines[i].startswith(":")):
            j = i
            depth = 0
            seen = False
            while j < len(lines):
                depth += lines[j].count("{") - lines[j].count("}")
                seen = seen or "{" in lines[j]
                if seen and depth <= 0:
                    break
                j += 1
            text = " ".join(lines[i : j + 1])
            pat = text.split(" is ", 1)[1].split("{", 1)[0] if " is " in text else ""
            out.append((i, j, m.group(1) or "", pat))
            i = j + 1
        else:
            i += 1
    return out


def guarded(lines, i):
    d = 0
    for k in range(i - 1, -1, -1):
        s = lines[k].strip()
        if s == "@endif":
            d += 1
        elif s.startswith("@ifndef") or s.startswith("@ifdef") or s.startswith("@if "):
            if d == 0:
                return s == f"@ifndef {define}"
            d -= 1
    return False


data = {f: open(f).read().split("\n") for f in files}
while True:
    live = {}
    wrap = {f: [] for f in files}
    for f, lines in data.items():
        for s, e, t, pat in ctors(lines):
            refs = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", pat))
            if guarded(lines, s):
                continue
            if refs & tables:
                wrap[f].append((s, e))
            elif t:
                live[t] = live.get(t, 0) + 1
    n = sum(len(v) for v in wrap.values())
    for f, spans in wrap.items():
        lines = data[f]
        for s, e in sorted(spans, reverse=True):
            lines[e + 1 : e + 1] = ["@endif"]
            lines[s:s] = [f"@ifndef {define}"]
    # tables whose every constructor is now guarded
    dead = set()
    for f, lines in data.items():
        for s, e, t, pat in ctors(lines):
            if t and t not in live and t not in tables:
                dead.add(t)
    print("wrapped", n, "constructors; tables now empty:", sorted(dead))
    if not dead and n == 0:
        break
    tables |= dead
    if n == 0 and not dead:
        break
    if n == 0:
        continue
for f, lines in data.items():
    open(f, "w").write("\n".join(lines))
