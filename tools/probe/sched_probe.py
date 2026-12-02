"""Probe which scheduling-word values nvdisasm accepts, per opcode.

usage: python3 sched_probe.py OUT.json ARCH [ARCH ...] -- WORDFILE [WORDFILE ...]
       python3 sched_probe.py --barriers OUT.json IN.json ARCH [ARCH ...] -- WORDFILE [...]

WORDFILE: hex words nvdisasm decodes (one per line, or JSON keys), e.g. the
corpus and the decoded sweep words of the architecture.  Words are grouped
by opcode (bits 0-11) and bit 91; for each group up to six seeds with
different mnemonics are taken, and on each seed nvdisasm is asked about:

  y1  bits 122-124 (operand reuse) = 0..7 with bit 109 set (stall 5)
  y0  the same with bit 109 clear (stall 5)
  wb  bits 110-112 (write barrier) = 0..7
  rb  bits 113-115 (read barrier) = 0..7

Each group is widened with variants of its seeds: one to four random bits
outside the opcode (bits 0-11), bit 91 and the scheduling word are flipped,
and where the seeds leave some reuse value with bit 109 set refused, up to
24 variants nvdisasm decodes are probed for those values alone, so operand
forms the seed words do not show are covered.

A barrier set probed as {7} alone is checked again on every single-bit flip
of bits 72-91 of up to 24 words of the group that nvdisasm decodes (forms such as CCTL's
predicate-writing .QFAULT take any write barrier); --barriers runs only this
round, on the groups of an existing result.

A value counts as accepted when any seed of the group accepts it (union),
so a value is recorded as refused only when every seed refuses it.  With
several architectures (languages shared by two) the union is taken again.
The result feeds sched_gate.py.
"""

from __future__ import annotations

import collections
import json
import random
import sys

import nv

BARRIERS = sys.argv[1] == "--barriers"
if BARRIERS:
    sys.argv.pop(1)
    prior = json.load(open(sys.argv[2]))
    sys.argv.pop(2)
out_path = sys.argv[1]
sep = sys.argv.index("--")
arches = [int(a.replace("sm_", "")) for a in sys.argv[2:sep]]
words: dict[tuple[int, int], list[tuple[int, str]]] = collections.defaultdict(list)
for fn in sys.argv[sep + 1 :]:
    txt = open(fn).read()
    try:
        items = [
            (int(k, 16), v if isinstance(v, str) else "")
            for k, v in json.loads(txt).items()
        ]
    except ValueError:
        items = []
        for ln in txt.splitlines():
            p = ln.split(None, 1)
            if p:
                items.append((int(p[0], 16), p[1] if len(p) > 1 else ""))
    for w, t in items:
        words[(w & 0xFFF, (w >> 91) & 1)].append((w, t))

CLEAR = (0xF << 105) | (1 << 109) | (0x3F << 110) | (0xF << 122)
rng = random.Random(5)
FLIP = [b for b in range(12, 105) if b != 91]


def normal(w: int) -> int:
    return (w & ~CLEAR) | (5 << 105) | (7 << 110) | (7 << 113)


groups: dict = {}
for key, ws in words.items():
    rng.shuffle(ws)
    bym: dict[str, int] = {}
    for w, t in ws:
        bym.setdefault(t.lstrip("@!UPT0123456 ").split(" ")[0], w)
    seeds = list(bym.values())[:3]
    for w in ws:
        if len(seeds) >= 3:
            break
        if w[0] not in seeds:
            seeds.append(w[0])
    groups[key] = seeds
cands = []
for key, seeds in ({} if BARRIERS else groups).items():
    for w in seeds:
        for _ in range(8):
            v = w
            for b in rng.sample(FLIP, rng.randint(1, 4)):
                v ^= 1 << b
            cands.append((key, normal(v)))
res = nv.decode_raw(arches[0], [c[1] for c in cands])
extra: dict = collections.defaultdict(list)
for (key, v), (k, t) in zip(cands, res):
    if k == "ok":
        extra[key].append(v)
plan = []
for key, seeds in groups.items():
    for w in seeds:
        base = normal(w)
        for v in range(8):
            plan.append((key, "y1", v, base | (1 << 109) | (v << 122)))
            plan.append((key, "y0", v, base | (v << 122)))
            plan.append((key, "wb", v, (base & ~(7 << 110)) | (v << 110)))
            plan.append((key, "rb", v, (base & ~(7 << 113)) | (v << 113)))

acc: dict = collections.defaultdict(
    lambda: {f: set() for f in ("y1", "y0", "wb", "rb")}
)
if BARRIERS:
    for k, v in prior.items():
        op, b91 = k.split("/")
        acc[(int(op, 16), int(b91))] = {f: set(v[f]) for f in ("y1", "y0", "wb", "rb")}
    groups = {k: v for k, v in groups.items() if k in acc}
    plan = []
for arch in arches:
    res = nv.decode_raw(arch, [p[-1] for p in plan])
    for (key, f, v, _), (k, _t) in zip(plan, res):
        if k == "ok":
            acc[key][f].add(v)
# second round: more forms for the reuse values with bit 109 set.  A seed
# whose register operand is RZ (255) refuses that operand's reuse bit, so the
# variants also get real registers in the operand fields (bits 24-31, 32-39,
# 64-71) the seed holds at 255.
rz = []
for key, seeds in ({} if BARRIERS else groups).items():
    for w in seeds:
        v = w
        for a in (24, 32, 64):
            if (v >> a) & 0xFF == 0xFF:
                v = (v & ~(0xFF << a)) | (rng.randrange(2, 200) << a)
        if v != w:
            rz.append((key, normal(v)))
for (key, v), (k, _t) in zip(rz, nv.decode_raw(arches[0], [r[1] for r in rz])):
    if k == "ok":
        extra[key].insert(0, v)
plan2 = []
for key, seeds in ({} if BARRIERS else groups).items():
    y1 = acc[key]["y1"]
    if y1 == set(range(8)) or not acc[key]["y0"]:
        continue
    for w in extra[key][:24]:
        for v in range(8):
            if v not in y1:
                plan2.append((key, v, normal(w) | (1 << 109) | (v << 122)))
for arch in arches:
    res = nv.decode_raw(arch, [p[-1] for p in plan2])
    for (key, v, _), (k, _t) in zip(plan2, res):
        if k == "ok":
            acc[key]["y1"].add(v)


def barrier_round(acc, groups):
    """Barrier sets of {7}: probe single-bit flips of bits 72-91 too."""
    flips = []
    for key, seeds in groups.items():
        if acc[key]["wb"] != {7} and acc[key]["rb"] != {7}:
            continue
        for w in [x for x, _t in words[key]][:24]:
            for b in range(72, 92):
                flips.append((key, normal(w ^ (1 << b))))
    ok = [
        (key, v)
        for (key, v), (k, _t) in zip(
            flips, nv.decode_raw(arches[0], [f[1] for f in flips])
        )
        if k == "ok"
    ]
    plan3 = []
    for key, v in ok:
        for f, a in (("wb", 110), ("rb", 113)):
            if acc[key][f] == {7}:
                plan3 += [(key, f, x, (v & ~(7 << a)) | (x << a)) for x in range(7)]
    for arch in arches:
        for (key, f, x, _), (k, _t) in zip(
            plan3, nv.decode_raw(arch, [p[-1] for p in plan3])
        ):
            if k == "ok":
                acc[key][f].add(x)


barrier_round(acc, groups)
out = {
    f"{k[0]:#x}/{k[1]}": {f: sorted(s) for f, s in v.items()}
    for k, v in acc.items()
    if v["y0"] and v["wb"] and v["rb"]
}
json.dump(out, open(out_path, "w"), indent=0, sort_keys=True)
print(len(out), "opcode groups")
