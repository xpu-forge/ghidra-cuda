"""Control-word validity of the 128-bit architectures, probed from nvdisasm.

usage: python validity.py probe ARCH        -> $PROBE_WORK/validity_sm<ARCH>.json
       python validity.py probe-fields ARCH -> $PROBE_WORK/validity_fields_sm<ARCH>.json
       python validity.py emit ARCH OUT     -> OUT (sass_valid_sm<ARCH>.sinc)

nvdisasm reads an 8-bit operand-execution value out of every word's control
bits -- stall [108:105], yield [109] and the three reuse flags [124:122] --
through one of a few tables chosen by the operation, and refuses the word when
the value is missing from that table ("undefined value 0x.. for table
'TABLES_opex_N'").  Operations without a register result also refuse any write
barrier [112:110] other than 7, and control operations any read barrier
[115:113] other than 7 ("Unrecognized operation for functional unit").

probe:
  1. Every word nvdisasm decodes (the release corpus and the declared-sweep
     words) is grouped by its 12-bit opcode.  Up to 150 words per opcode are
     re-encoded with the value 0x10 (refused by every table) and the error
     names the table the word uses.
  2. Each table is enumerated over all 256 values on four words; the words
     must agree.
  3. Where one opcode's words use several tables, every bit of [104:16] of
     16 words is flipped; the bits whose flip changes the table are the
     selector, and each selector combination is read again on every word.
  4. Twelve words per opcode are re-encoded with every write/read barrier
     pair: the allowed set is either everything, write barrier 7, read
     barrier 7, or both.  Where an opcode's words differ (CCTL's cache
     operation, OUT's mode), the bits of [104:64] whose flip changes the
     requirement are found as in 3 and each combination read on every word;
     failing that, the fewest bits that separate the decoded words.  A
     combination no decoded word has gets no requirement.
  5. Opcodes with no decoded word are tried with 256 random operand fields;
     those nvdisasm never decodes are refused outright.
  6. The model is checked against every decoded word; a rule a decoded word
     breaks is dropped.

probe-fields learns the legal combinations of the operation's own fixed
fields (conversion types, modes) per opcode: on eight decoded words each bit
of [104:16] is flipped, and the bits whose flip alone makes nvdisasm refuse
the word ("Unrecognized operation") are enumerated together (up to ten).  A
combination is refused only when nvdisasm refuses it on every one of the
words; combinations seen in decoded words are always allowed.

emit writes the sub-table vx_ok (one constructor per cube of an exact cube
cover of the opcodes sharing a rule) and one vx_opexN per table.  vx_ok is a
pattern-only operand of pred_exec, so a word that fails it decodes as no
instruction.  The bits it reads are the vxb_N fields of
sass_fix_ampere_fields.sinc.
"""

import collections
import glob
import itertools
import json
import os
import random
import re
import sys

import nv

OPEX = [105, 106, 107, 108, 109, 122, 123, 124]  # value bit i -> word bit
CLR = sum(1 << b for b in OPEX + [125])
FIELDS = set(range(105)) | set(OPEX)
TAB = re.compile(r"undefined value 0x[0-9a-f]+ for table '(TABLES_opex_\d+)'")


def enc(w, v):
    """w with opex value v in its control bits (bit 125 cleared)."""
    x = w & ~CLR
    for i, b in enumerate(OPEX):
        x |= ((v >> i) & 1) << b
    return x


def opex(w):
    return sum(((w >> b) & 1) << i for i, b in enumerate(OPEX))


def table_of(r):
    if r[0] == "ok":
        return "OK"
    m = TAB.search(r[1])
    return m.group(1) if m else "ERR"


def decoded_words(sm):
    """Every word nvdisasm 12.9.1 decodes on this SM: release corpus + sweep."""
    out = set()
    rel = os.environ["RELEASE_OUT"] + f"/words/12.9.1/{sm}.json"
    out |= {int(k, 16) for k in json.load(open(rel))}
    sw = os.environ["SWEEP_OUT"]
    for p in glob.glob(f"{sw}/words/{sm}/*.txt"):
        pop = os.path.basename(p)[:-4]
        verdicts = f"{sw}/perword/{sm}/{pop}.nv-12.9.1.jsonl"
        for w, ln in zip(open(p).read().split(), open(verdicts)):
            if json.loads(ln)[0] == "decoded":
                out.add(int(w, 16))
    return out


def probe(arch):
    sm = f"sm_{arch}"
    rng = random.Random(arch)
    words = decoded_words(sm)
    byop = collections.defaultdict(list)
    for w in sorted(words):
        byop[w & 0xFFF].append(w)

    # 1. table per sampled word
    samp = {op: rng.sample(ws, min(150, len(ws))) for op, ws in byop.items()}
    flat = [w for ws in samp.values() for w in ws]
    res = nv.decode(arch, [enc(w, 0x10) for w in flat])
    tabs_of = collections.defaultdict(collections.Counter)
    by_table = collections.defaultdict(list)
    for w, r in zip(flat, res):
        t = table_of(r)
        tabs_of[w & 0xFFF][t] += 1
        if t.startswith("TABLES"):
            by_table[t].append(w)

    # 2. contents of each table
    tables = {}
    for t, ws in sorted(by_table.items()):
        sets = set()
        for w in rng.sample(ws, min(4, len(ws))):
            r = nv.decode(arch, [enc(w, v) for v in range(256)])
            sets.add(frozenset(v for v, x in enumerate(r) if x[0] == "ok"))
        if len(sets) == 1:
            tables[t] = sorted(next(iter(sets)))

    # 3. selector bits of opcodes with several tables
    seps = {}
    for op, c in tabs_of.items():
        if len([t for t in c if t.startswith("TABLES")]) < 2:
            continue
        ws = rng.sample(byop[op], min(16, len(byop[op])))
        flips = [enc(w ^ (1 << b), 0x10) for w in ws for b in range(16, 105)]
        r = nv.decode(arch, flips + [enc(w, 0x10) for w in ws])
        base = r[len(flips) :]
        bits = set()
        for i in range(len(ws)):
            t0 = table_of(base[i])
            for k, b in enumerate(range(16, 105)):
                t = table_of(r[i * 89 + k])
                if t.startswith("TABLES") and t0.startswith("TABLES") and t != t0:
                    bits.add(b)
        bits = sorted(bits)
        if len(bits) > 4:
            continue
        cells = collections.defaultdict(collections.Counter)
        pr, keys = [], []
        for w in ws:
            for combo in itertools.product((0, 1), repeat=len(bits)):
                x = w
                for b, v in zip(bits, combo):
                    x = (x & ~(1 << b)) | (v << b)
                pr.append(enc(x, 0x10))
                keys.append("".join(map(str, combo)))
        for k, r in zip(keys, nv.decode(arch, pr)):
            cells[k][table_of(r)] += 1
        seps[op] = {"bits": bits, "cells": {k: dict(v) for k, v in cells.items()}}

    # 4. barrier rule per opcode
    bars = {}
    pr, keys = [], []
    for op, ws in byop.items():
        for w in rng.sample(ws, min(12, len(ws))):
            for wb in range(8):
                for rb in range(8):
                    pr.append((w & ~(0x3F << 110)) | (wb << 110) | (rb << 113))
                    keys.append((op, w, wb * 8 + rb))
    allowed = collections.defaultdict(lambda: collections.defaultdict(set))
    for (op, w, k), r in zip(keys, nv.decode(arch, pr)):
        allowed[op][w]
        if r[0] == "ok":
            allowed[op][w].add(k)
    mixed = []
    for op, per in allowed.items():
        sets = {frozenset(s) for s in per.values()}
        if len(sets) != 1:
            mixed.append(op)
            continue
        s = next(iter(sets))
        if s == {63}:
            bars[op] = "both"
        elif s == {56 + r for r in range(8)}:
            bars[op] = "wb"
        elif s == {w * 8 + 7 for w in range(8)}:
            bars[op] = "rb"
    for op in mixed:
        sep = barrier_selector(arch, rng.sample(byop[op], min(16, len(byop[op]))))
        if not sep:
            sep = barrier_selector_search(
                arch, rng.sample(byop[op], min(3000, len(byop[op])))
            )
        if sep:
            bars[op] = sep

    # 5. opcodes nothing decodes
    ctl = (0x3F << 110) | (7 << 12)
    pr = []
    for op in range(4096):
        if op in byop:
            continue
        for i in range(256):
            if i < 64:
                body = rng.getrandbits(128) & ((1 << (16 + 8 * (i % 12))) - 1)
            else:
                body = rng.getrandbits(105)
            body &= ((1 << 105) - 1) & ~0xFFFF
            pr.append((op, body | op | ctl))
    alive = {
        op
        for (op, _), r in zip(pr, nv.decode(arch, [p[1] for p in pr]))
        if r[0] == "ok"
    }
    dead = sorted({op for op, _ in pr} - alive)

    model = {
        "tables": tables,
        "table_of": {op: dict(c) for op, c in tabs_of.items()},
        "seps": seps,
        "bars": bars,
        "dead": dead,
    }
    # 6. drop what a decoded word breaks
    model["dropped"] = sorted(set(violations(model, words)))
    path = os.path.join(os.environ["PROBE_WORK"], f"validity_sm{arch}.json")
    with open(path, "w") as f:
        json.dump(model, f)
    print(
        path,
        len(tables),
        "tables,",
        len(dead),
        "dead opcodes, dropped",
        model["dropped"],
    )


BARRIER = {
    (False, True): "wb",
    (True, False): "rb",
    (False, False): "both",
    (True, True): None,
}


def barrier_classes(arch, words):
    """(write barrier free, read barrier free) per word; None if the word is refused."""
    pr = []
    for w in words:
        w = w & ~(0x3F << 110)
        pr += [w | (0x3F << 110), w | (7 << 113), w | (7 << 110)]
    r = nv.decode(arch, pr)
    return [
        (
            (r[3 * i + 1][0] == "ok", r[3 * i + 2][0] == "ok")
            if r[3 * i][0] == "ok"
            else None
        )
        for i in range(len(words))
    ]


def barrier_selector(arch, ws):
    """Bits of [104:64] that decide an opcode's barrier requirement, and the
    requirement for each of their combinations (None where it varies)."""
    base = barrier_classes(arch, ws)
    flips = [w ^ (1 << b) for w in ws for b in range(64, 105)]
    fc = barrier_classes(arch, flips)
    bits = sorted(
        {
            b
            for i, w in enumerate(ws)
            for k, b in enumerate(range(64, 105))
            if base[i] and fc[i * 41 + k] and fc[i * 41 + k] != base[i]
        }
    )
    if not bits or len(bits) > 5:
        return None
    pr, keys = [], []
    for w in ws:
        for combo in itertools.product((0, 1), repeat=len(bits)):
            x = w
            for b, v in zip(bits, combo):
                x = (x & ~(1 << b)) | (v << b)
            pr.append(x)
            keys.append("".join(map(str, combo)))
    seen = collections.defaultdict(set)
    for k, c in zip(keys, barrier_classes(arch, pr)):
        if c:
            seen[k].add(BARRIER[c])
    cells = {k: next(iter(v)) if len(v) == 1 else None for k, v in seen.items()}
    return {"bits": bits, "cells": cells}


def probe_fields(arch):
    sm = f"sm_{arch}"
    rng = random.Random(arch + 1)
    words = decoded_words(sm)
    byop = collections.defaultdict(list)
    for w in sorted(words):
        byop[w & 0xFFF].append(w)
    unrec = "Unrecognized operation"
    out = {}
    for op, ws in sorted(byop.items()):
        samp = rng.sample(ws, min(8, len(ws)))
        flips = [w ^ (1 << b) for w in samp for b in range(16, 105)]
        r = nv.decode(arch, flips)
        hits = collections.Counter(
            b
            for i in range(len(samp))
            for k, b in enumerate(range(16, 105))
            if r[i * 89 + k][0] != "ok" and unrec in r[i * 89 + k][1]
        )
        bits = sorted(b for b, _ in hits.most_common(10))
        if not bits:
            continue
        refused = None
        for w in samp:
            pr = []
            for v in range(1 << len(bits)):
                x = w
                for i, b in enumerate(bits):
                    x = (x & ~(1 << b)) | (((v >> i) & 1) << b)
                pr.append(x)
            bad = {
                v
                for v, x in enumerate(nv.decode(arch, pr))
                if x[0] != "ok" and unrec in x[1]
            }
            refused = bad if refused is None else refused & bad
        seen = {sum(((w >> b) & 1) << i for i, b in enumerate(bits)) for w in ws}
        allowed = sorted(set(range(1 << len(bits))) - (refused - seen))
        if len(allowed) < 1 << len(bits):
            out[op] = {"bits": bits, "allowed": allowed}
    path = os.path.join(os.environ["PROBE_WORK"], f"validity_fields_sm{arch}.json")
    with open(path, "w") as f:
        json.dump(out, f)
    print(path, len(out), "opcodes with field legality")


def barrier_selector_search(arch, ws):
    """Fallback when single flips refuse the word: the fewest bits of [104:64]
    (up to three) whose values separate the decoded words' requirements."""
    cls = barrier_classes(arch, ws)
    rows = [(w, BARRIER[c]) for w, c in zip(ws, cls) if c]
    for k in (1, 2, 3):
        for bits in itertools.combinations(range(64, 105), k):
            cells = {}
            for w, b in rows:
                key = "".join(str((w >> x) & 1) for x in bits)
                if cells.setdefault(key, b) != b:
                    break
            else:
                return {"bits": list(bits), "cells": cells}
    return None


def rules(model):
    """op -> (table or None, separator or None, barrier or None); dead ops absent."""
    drop = {tuple(x) for x in model.get("dropped", [])}
    tables = {t: set(v) for t, v in model["tables"].items()}
    out = {}
    for op in range(4096):
        if op in model["dead"]:
            continue
        bar = model["bars"].get(op, model["bars"].get(str(op)))
        if (op, "bar") in drop:
            bar = None
        c = model["table_of"].get(op, model["table_of"].get(str(op), {}))
        sep = model["seps"].get(op, model["seps"].get(str(op)))
        ts = [t for t in c if t in tables]
        if (op, "opex") in drop:
            out[op] = (None, None, bar)
        elif sep:
            cells = {}
            for k, cc in sep["cells"].items():
                tt = {t: n for t, n in cc.items() if t in tables}
                cells[k] = (
                    next(iter(tt)) if len(tt) == 1 and sum(tt.values()) >= 3 else None
                )
            out[op] = (None, (sep["bits"], cells), bar)
        elif len(ts) == 1:
            out[op] = (ts[0], None, bar)
        else:
            out[op] = (None, None, bar)
    return out, tables


def violations(model, words):
    rl, tables = rules(model)
    for w in words:
        op = w & 0xFFF
        if op not in rl:
            yield (op, "dead")
            continue
        t, sep, bar = rl[op]
        if isinstance(bar, dict):
            bar = bar["cells"].get("".join(str((w >> b) & 1) for b in bar["bits"]))
        if (
            bar in ("both", "wb")
            and (w >> 110) & 7 != 7
            or bar in ("both", "rb")
            and (w >> 113) & 7 != 7
        ):
            yield (op, "bar")
        if sep:
            t = sep[1].get("".join(str((w >> b) & 1) for b in sep[0]))
        if t and opex(w) not in tables[t]:
            yield (op, "opex")


def add_fields(arch, text):
    """Require each opcode's legal field combinations (probe-fields) on its
    vx_ok constructors; opcodes sharing a constructor are split out."""
    path = os.path.join(os.environ["PROBE_WORK"], f"validity_fields_sm{arch}.json")
    if not os.path.exists(path):
        return text
    legal = {int(k): v for k, v in json.load(open(path)).items()}
    out, extra = [], []
    for ln in text.split("\n"):
        m = re.match(r"vx_ok: is (.*) \{ \}$", ln)
        if not m:
            out.append(ln)
            continue
        cons = m.group(1).split(" & ")
        fixed = {}
        op_m = re.match(r"op_full=0x([0-9a-f]+)$", cons[0])
        if op_m:
            ops = [int(op_m.group(1), 16)]
        else:
            for c in cons:
                mm = re.match(r"vxb_(\d+)=(\d)$", c)
                if mm and int(mm.group(1)) < 12:
                    fixed[int(mm.group(1))] = int(mm.group(2))
            ops = [
                o
                for o in range(4096)
                if all((o >> b) & 1 == v for b, v in fixed.items())
            ]
        hit = [o for o in ops if o in legal]
        if not hit:
            out.append(ln)
            continue
        rest = [
            c
            for c in cons
            if not re.match(r"(vxb_([0-9]|1[01])=\d|op_full=0x[0-9a-f]+)$", c)
        ]
        for o in ops:
            # each opcode of the cube on its own, with its legality table if any
            c2 = [f"op_full=0x{o:x}"] + rest
            if o in legal:
                c2.append(f"vx_fl{o:03x}")
            out.append(f"vx_ok: is {' & '.join(c2)} {{ }}")
    for o, v in sorted(legal.items()):
        for cube in best_cover(v["allowed"], len(v["bits"])):
            cons = " & ".join(
                f"vxb_{v['bits'][i]}={x}" for i, x in sorted(cube.items())
            )
            extra.append(f"vx_fl{o:03x}: is {cons or 'epsilon'} {{ }}")
    i = next(k for k, ln in enumerate(out) if ln.startswith("vx_ok"))
    return "\n".join(out[:i] + extra + [""] + out[i:])


def cover(vals, nbits, order):
    """Exact cube cover of a set of n-bit values, as [{bit: value}]."""
    res = []

    def rec(fixed, vs, k):
        if not vs:
            return
        if len(vs) == 1 << (nbits - len(fixed)):
            res.append(dict(fixed))
            return
        b = order[k]
        for v in (0, 1):
            rec({**fixed, b: v}, [x for x in vs if (x >> b) & 1 == v], k + 1)

    rec({}, sorted(set(vals)), 0)
    return res


def best_cover(vals, nbits):
    rng = random.Random(0)
    orders = [list(range(nbits - 1, -1, -1)), list(range(nbits))]
    orders += [rng.sample(range(nbits), nbits) for _ in range(200)]
    return min((cover(vals, nbits, o) for o in orders), key=len)


BAR = {
    "both": "ctrl_wrtdb=7 & ctrl_readb=7",
    "wb": "ctrl_wrtdb=7",
    "rb": "ctrl_readb=7",
    None: "",
}
HEAD = """\
# Control-word validity for sm_{arch} (tools/probe/validity.py).
#
# Every instruction carries an 8-bit operand-execution value built from its
# control bits: stall count [108:105], yield [109] and the three operand reuse
# flags [124:122]. Each operation reads that value through one of a handful of
# tables, and a value missing from its table makes the word invalid. Operations
# with no register result also require write barrier [112:110] = 7, and the
# control operations additionally read barrier [115:113] = 7. Opcodes outside
# vx_ok decode nowhere. vx_ok is a pattern-only operand of pred_exec, so a word
# that fails it decodes as no instruction.
"""


def emit(arch, out):
    model = json.load(
        open(os.path.join(os.environ["PROBE_WORK"], f"validity_sm{arch}.json"))
    )
    rl, tables = rules(model)
    key = {t: t.replace("TABLES_opex_", "") for t in tables}
    lines = [HEAD.format(arch=arch)]
    for t, vals in sorted(tables.items()):
        for cube in best_cover(vals, 8):
            cons = " & ".join(f"vxb_{OPEX[b]}={v}" for b, v in sorted(cube.items()))
            lines.append(f"vx_opex{key[t]}: is {cons or 'epsilon'} {{ }}")
    lines.append("")
    groups = collections.defaultdict(list)
    for op, r in rl.items():
        if r[1] is None and not isinstance(r[2], dict):
            groups[(r[0], r[2])].append(op)
    for (t, bar), ops in sorted(groups.items(), key=lambda kv: str(kv[0])):
        for cube in best_cover(ops, 12):
            if len(cube) == 12:
                cons = [f"op_full=0x{sum(v << b for b, v in cube.items()):x}"]
            else:
                cons = [f"vxb_{b}={v}" for b, v in sorted(cube.items())]
            if t:
                cons.append(f"vx_opex{key[t]}")
            if BAR[bar]:
                cons.append(BAR[bar])
            lines.append(f"vx_ok: is {' & '.join(cons) or 'epsilon'} {{ }}")
    for op, (tab, sep, bar) in sorted(rl.items()):
        if sep is None and not isinstance(bar, dict):
            continue
        tbits = sep[0] if sep else []
        bbits = bar["bits"] if isinstance(bar, dict) else []
        bits = sorted(set(tbits) | set(bbits))
        for combo in itertools.product((0, 1), repeat=len(bits)):
            val = dict(zip(bits, combo))
            t = sep[1].get("".join(str(val[b]) for b in tbits)) if sep else tab
            if sep and "".join(str(val[b]) for b in tbits) not in sep[1]:
                t = None
            b = bar["cells"].get("".join(str(val[b]) for b in bbits)) if bbits else bar
            cons = [f"op_full=0x{op:x}"] + [f"vxb_{x}={val[x]}" for x in bits]
            if t:
                cons.append(f"vx_opex{key[t]}")
            if BAR[b]:
                cons.append(BAR[b])
            lines.append(f"vx_ok: is {' & '.join(cons)} {{ }}")
    text = "\n".join(lines) + "\n"
    text = add_fields(arch, text)
    used = {int(x) for x in re.findall(r"vxb_(\d+)", text)}
    assert used <= FIELDS, used - FIELDS
    with open(out, "w") as f:
        f.write(text)
    print(out, sum(ln.startswith("vx_ok") for ln in lines), "vx_ok constructors")


if __name__ == "__main__":
    if sys.argv[1] == "probe":
        probe(int(sys.argv[2]))
    elif sys.argv[1] == "probe-fields":
        probe_fields(int(sys.argv[2]))
    else:
        emit(int(sys.argv[2]), sys.argv[3])
