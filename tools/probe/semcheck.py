"""Compare the p-code two languages give the same words.

python3 semcheck.py <arch> <installed-ghidra> <hand-written-ghidra> [words-file]

For every word (the corpus by default) that nvdisasm decodes and the
hand-written language renders exactly, the installed language's p-code is
classed as the same (after renaming temporaries), generic (a per-mnemonic
user operation where the hand-written grammar has real p-code), or
different.  A different body is a semantic defect unless explained."""

import collections
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_arch as BA  # noqa: E402
import ghd  # noqa: E402
import nv  # noqa: E402


def pcode(ghidra: Path, lang: str, arch: int, words: list[int]):
    b, addrs = nv._layout(arch, words)
    with tempfile.TemporaryDirectory(dir=nv.TMP) as d:
        p = Path(d) / "w.bin"
        p.write_bytes(b)
        out = Path(d) / "o.txt"
        af = Path(d) / "a.txt"
        af.write_text("\n".join(map(str, addrs)))
        cmd = [
            str(ghidra / "support" / "analyzeHeadless"),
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
            res.append((parts[0], parts[1:]))
        return res


VN = re.compile(r"\((\w+), (0x[0-9a-f]+), (\d+)\)")
SP = re.compile(r"\(space, (\w+)\)")


def _vn(t: str):
    m = SP.fullmatch(t.strip())
    if m:
        return ("space", m.group(1), 0)
    m = VN.fullmatch(t.strip())
    return (m.group(1), int(m.group(2), 16), int(m.group(3))) if m else None


# zero registers read as 0 and true predicates as 1; writes to them vanish
CONST_REGS = {(0x3FC, 4): 0, (0x4FC, 4): 0, (0x507, 1): 1, (0x517, 1): 1}
COMMUTATIVE = {
    "INT_ADD",
    "INT_MULT",
    "INT_AND",
    "INT_OR",
    "INT_XOR",
    "FLOAT_ADD",
    "FLOAT_MULT",
    "INT_EQUAL",
    "INT_NOTEQUAL",
    "BOOL_AND",
    "BOOL_OR",
    "BOOL_XOR",
    "FLOAT_EQUAL",
    "FLOAT_NOTEQUAL",
}


def trunc(e, sz):
    """The low sz bytes of expression e."""
    if e[0] == "c":
        return ("c", e[1] & ((1 << (8 * sz)) - 1), sz)
    if e[0] in ("INT_ZEXT", "INT_SEXT") and _size(e[2]) == sz:
        return e[2]
    if e[0] in ("INT_ADD", "INT_MULT", "INT_SUB", "INT_AND", "INT_OR", "INT_XOR"):
        return simplify((e[0], sz) + tuple(trunc(x, sz) for x in e[2:]))
    if _size(e) == sz:
        return e
    return ("trunc", sz, e)


def _size(e):
    if e[0] in ("c", "r"):
        return e[-1]
    if e[0] in ("in",):
        return e[3]
    if e[0] == "load":
        return e[3]
    if e[0] in ("trunc", "piece"):
        return e[1]
    if len(e) > 1 and isinstance(e[1], int):
        return e[1]
    return None


def simplify(e):
    op = e[0]
    if op in COMMUTATIVE:
        args = sorted(e[2:], key=repr)
        e = (op, e[1]) + tuple(args)
    ins = e[2:]
    cs = [x[1] if x[0] == "c" else None for x in ins]
    sz = e[1]
    mask = (1 << (8 * sz)) - 1 if isinstance(sz, int) else 0
    if op == "INT_ADD":
        rest = [x for x in ins if not (x[0] == "c" and x[1] == 0)]
        if len(rest) == 1:
            return rest[0]
        if all(c is not None for c in cs):
            return ("c", sum(cs) & mask, sz)
    if op == "INT_MULT":
        rest = [x for x in ins if not (x[0] == "c" and x[1] == 1)]
        if len(rest) == 1:
            return rest[0]
        if all(c is not None for c in cs):
            return ("c", (cs[0] * cs[1]) & mask, sz)
    if op == "INT_OR" and any(c == 0 for c in cs):
        rest = [x for x in ins if not (x[0] == "c" and x[1] == 0)]
        if len(rest) == 1:
            return rest[0]
    if op == "INT_LEFT" and all(c is not None for c in cs):
        return ("c", (cs[0] << cs[1]) & mask, sz)
    if op in ("INT_ZEXT", "INT_SEXT") and cs[0] is not None:
        return ("c", cs[0], sz)
    return e


def effects(ops: list[str]) -> tuple:
    """What the p-code does, as expressions over the inputs: the final value
    of every 4-byte register slot written, and the ordered stores, branches
    and user operations.  Temporaries disappear, constants fold, zero
    registers read as zero, and a LOAD/STORE in the register space at a
    constant offset reads/writes that register (the hand-written grammar
    reaches 64-bit register pairs that way)."""
    val: dict = {}
    regs: dict = {}  # (offset, size) -> expr, latest write
    eff: list = []

    def read_reg(off, sz):
        if (off, sz) in CONST_REGS:
            return ("c", CONST_REGS[(off, sz)], sz)
        if (off, sz) in regs:
            return regs[(off, sz)]
        for (o, s_), e in regs.items():
            if o <= off and off + sz <= o + s_:
                if off == o:
                    return trunc(e, sz)
                return ("piece", sz, off - o, e)
        if sz == 8 and ((off, 4) in regs or (off + 4, 4) in regs):
            return ("concat", read_reg(off + 4, 4), read_reg(off, 4))
        return ("r", off, sz)

    def write_reg(off, sz, e):
        for k in [k for k in regs if k[0] < off + sz and off < k[0] + k[1]]:
            del regs[k]
        regs[(off, sz)] = e

    def get(v):
        sp, off, sz = v
        if sp == "space":
            return ("space", off)
        if sp == "const":
            return ("c", off, sz)
        if sp == "register":
            return read_reg(off, sz)
        if (sp, off, sz) in val:
            return val[(sp, off, sz)]
        for (s2, o, z), e in val.items():
            if s2 == sp and o == off and z > sz:
                return trunc(e, sz)
        return ("in", sp, off, sz)

    for line in ops:
        line = line.strip()
        if line.startswith("---"):
            out, rest = None, line[3:].strip()
        else:
            m = re.match(r"(\(\w+, 0x[0-9a-f]+, \d+\))\s+(.*)", line)
            if not m:
                eff.append(("?", line))
                continue
            out, rest = _vn(m.group(1)), m.group(2)
        opname, _, args = rest.partition(" ")
        ins = [_vn(a) for a in args.split(" , ")] if args.strip() else []
        if any(x is None for x in ins):
            eff.append(("?", line))
            continue
        ev = [get(x) for x in ins]
        if opname == "LOAD":
            sz = out[2]
            addr = ev[1]
            if ins[0][1] == "register" and addr[0] == "c":
                res = read_reg(addr[1], sz)
            else:
                res = ("load", ins[0][1], addr, sz)
        elif opname == "STORE":
            addr = ev[1]
            if ins[0][1] == "register" and addr[0] == "c":
                write_reg(addr[1], ins[2][2], ev[2])
            else:
                eff.append(("store", ins[0][1], addr, ev[2]))
            continue
        elif out is None:
            eff.append((opname,) + tuple(ev))
            continue
        elif opname == "COPY":
            res = ev[0]
        elif opname == "SUBPIECE":
            res = (
                ("piece", out[2], ev[1][1], ev[0]) if ev[1][1] else trunc(ev[0], out[2])
            )
        else:
            res = simplify((opname, out[2]) + tuple(ev))
        if out[0] == "register":
            write_reg(out[1], out[2], res)
        else:
            val[out] = res
    # compare register state in 4-byte slots
    slots = {}
    for (off, sz), e in regs.items():
        if (off, sz) in CONST_REGS:
            continue
        if sz == 8:
            slots[off] = trunc(e, 4)
            slots[off + 4] = ("piece", 4, 4, e)
        else:
            slots[off] = e
    return (tuple(sorted(slots.items(), key=repr)), tuple(eff))


def norm(ops: list[str]) -> tuple:
    return effects(ops)


def generic(ops: list[str]) -> bool:
    return any(re.search(r"CALLOTHER \(const, 0x[0-9a-f]+, 4\)", op) for op in ops)


def main(argv):
    arch = int(argv[1])
    inst, hw = Path(argv[2]), Path(argv[3])
    if len(argv) > 4:
        words = [int(x, 16) for x in Path(argv[4]).read_text().split()]
    else:
        words = BA.corpus_words(arch)
    lang = f"SASS:LE:64:sm_{arch}"
    cache = (
        Path(os.environ["SEMCHECK_CACHE"]) if os.environ.get("SEMCHECK_CACHE") else None
    )
    if cache is not None and cache.exists():
        # an earlier run's dumps (re-classify without running Ghidra)
        words, ref, gi, gh = json.loads(cache.read_text())
    else:
        ref = nv.decode_raw(arch, words)
        gi = pcode(inst, lang, arch, words)
        gh = pcode(hw, lang, arch, words)
        if cache is not None:
            cache.write_text(json.dumps([words, ref, gi, gh]))
    c = collections.Counter()
    ex = collections.defaultdict(list)
    for w, (k, t), (it, iops), (ht, hops) in zip(words, ref, gi, gh):
        if k != "ok" or not BA.same_meaning(ht, t):
            continue
        if norm(iops) == norm(hops):
            key = "same"
        elif generic(iops) and not generic(hops):
            key = "generic where hand-written is real"
        elif generic(iops) and generic(hops):
            key = "generic in both"
        else:
            key = "different"
        c[key] += 1
        ex[key].append((w, t.strip(), iops, hops))
    print(dict(c))
    for key in ("different", "generic where hand-written is real"):
        mn = collections.Counter(
            re.sub(r"^@!?U?P\w+\s+", "", t).split()[0] for _, t, _, _ in ex[key]
        )
        print("==", key, mn.most_common(30))
    shown = set()
    for w, t, iops, hops in ex["different"]:
        mn = re.sub(r"^@!?U?P\w+\s+", "", t).split()[0]
        if mn in shown:
            continue
        shown.add(mn)
        print(f"\n{w:#x} {t}\n  installed:    " + "\n                ".join(iops))
        print("  hand-written: " + "\n                ".join(hops))


if __name__ == "__main__":
    main(sys.argv)
