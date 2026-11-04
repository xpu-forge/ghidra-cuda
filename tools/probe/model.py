"""Infer a rendering model for one instruction form by probing nvdisasm.

A form is identified by a seed word.  The model says, for every bit of the
word, whether it is
  * fixed      -- part of the form's identity (flipping it changes the base
                  mnemonic or the operand kinds, or nvdisasm refuses the word),
  * ignored    -- flipping it changes nothing nvdisasm prints, or
  * in a group -- a set of bits whose value controls one or more segments
                  of the rendered text.

The rendered text (guard predicate removed) is modelled as
    skel[0] + seg(g_a, 0) + skel[1] + seg(g_b, 0) + ...
i.e. constant atoms interleaved with segments, each segment a function of a
single group's bits.  Groups are enumerated exhaustively when small; wide
groups whose segment is a number are fitted as value = sext(bits) * scale.
"""

from __future__ import annotations

import difflib
import itertools
import random
import re
from dataclasses import dataclass, field

import nv

ATOM_RE = re.compile(
    r"\u00a7-?0x[0-9a-fA-F]+|0x[0-9a-fA-F]+|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?(?:e[+-]?\d+)?|\s+|."
)
GUARD_RE = re.compile(r"^@!?U?P[T0-9]\s+")
ENUM_LIMIT = 14  # bits; larger groups must fit a numeric rule


REAL_CTRL128 = (
    0x000FE200078E0205 >> 41
) & 0x7FFFFF  # bits 105..127 of a compiler-emitted IMAD


def reserved(t: str) -> bool:
    """nvdisasm's spelling of a reserved field value: INVALIDn (12.6), ???n (12.9)."""
    return "INVALID" in t or "???" in t


def normalise_seed(w: int, arch: int) -> int:
    """Guard -> PT, and (SM70+) real-code scheduling bits."""
    if arch >= 70:
        w = (w & ~(0xF << 12)) | (7 << 12)
        w = (w & ~(0x7FFFFF << 105)) | (REAL_CTRL128 << 105)
    else:
        w = (w & ~(0xF << 16)) | (7 << 16)
    if arch >= 100:
        w &= ~(
            3 << 102
        )  # ?PM hint bits: compilers never set them; nvdisasm then drops the mnemonic
    return w


def strip_guard(t: str) -> str:
    return GUARD_RE.sub("", t.strip())


def atoms(t: str) -> list[str]:
    return [a for a in ATOM_RE.findall(t) if not a.isspace()]


def base_mnem(t: str) -> str:
    a = atoms(t)
    return a[0] if a else ""


KIND_RE = [
    ("cx", re.compile(r"^-?\|?cx\[")),
    ("c", re.compile(r"^-?\|?~?c\[")),
    ("mem", re.compile(r"^\[|^desc\[|^a\[|^g\[|^l\[|^s\[")),
    ("ur", re.compile(r"^-?\|?!?~?UR(\d+|Z)")),
    ("up", re.compile(r"^!?UP(\d|T)")),
    ("r", re.compile(r"^-?\|?~?R(\d+|Z)")),
    ("p", re.compile(r"^!?P(\d|T)")),
    ("sr", re.compile(r"^SR")),
    ("b", re.compile(r"^B\d")),
    ("imm", re.compile(r"^-?(0x[0-9a-fA-F]+|\d|[+-]?INF|[+-]?QNAN|[+-]?NAN)")),
]


# 64-bit words (sm_5x/6x): a {...} list is one operand (set per arch, with
# gcheck.for_arch)
BRACE_LIST = [False]


def split_operands(t: str) -> list[str]:
    t = strip_guard(t)
    if " " not in t:
        return []
    rest = t.split(" ", 1)[1]
    out, depth, cur = [], 0, ""
    opn, cls = ("[({", "])}") if BRACE_LIST[0] else ("[(", "])")
    for ch in rest:
        if ch in opn:
            depth += 1
        elif ch in cls:
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


NUM_OP = re.compile(r"^(-?)\u00a7?(-?)(0x[0-9a-fA-F]+|\d+)$")


def mode_flip(t0: str, t: str) -> bool:
    """A flip that changes the mnemonic's modifiers and changes a number by
    other than one bit's worth (RET.ABS 0x10 -> RET.REL 0x140): a mode bit
    that reinterprets the number, not part of it.  Kept fixed, so each mode
    is learned as a form of its own."""
    for x, y in zip(split_operands(t0), split_operands(t)):
        # a memory operand that switches addressing mode (a descriptor, a
        # 64-bit base): the fields after it mean something else
        if x.startswith(("[", "desc[")) and (
            x.startswith("desc[") != y.startswith("desc[")
            or (".64" in x) != (".64" in y)
        ):
            return True
    if t0.split(" ", 1)[0] == t.split(" ", 1)[0]:
        return False
    for x, y in zip(split_operands(t0), split_operands(t)):
        mx, my = NUM_OP.match(x.split()[-1]), NUM_OP.match(y.split()[-1])
        if x == y or not (mx and my):
            continue
        if ("\u00a7" in x) != ("\u00a7" in y):
            return True  # absolute <-> PC-relative
        a = int(mx.group(3), 0) * (-1 if mx.group(1) or mx.group(2) else 1)
        b = int(my.group(3), 0) * (-1 if my.group(1) or my.group(2) else 1)
        d = abs(a - b)
        if d & (d - 1):
            return True
    return False


def kinds(t: str) -> tuple:
    ks = []
    for op in split_operands(t):
        k = "other"
        for name, rx in KIND_RE:
            if rx.search(op):
                k = name
                break
        ks.append(k)
    return (base_mnem(t), tuple(ks))


@dataclass
class Segment:
    anchor: tuple[
        int, int
    ]  # [i, j) range of seed atoms this segment replaces (i==j: insertion at i)
    render: dict[int, str]  # group value -> text


@dataclass
class Group:
    bits: list[int]  # LSB first
    values: dict[int, list[str]] = field(
        default_factory=dict
    )  # value -> segment texts (per segment)
    rejected: set[int] = field(default_factory=set)
    numeric: dict | None = None  # fitted rule for wide groups
    segments: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class Model:
    arch: int
    seed: int
    text: str
    skel: list[str]
    fixed: dict[int, int]
    ignored: list[int]
    groups: list[Group]
    notes: list[str] = field(default_factory=list)
    children: list["Model"] = field(default_factory=list)

    def route(self, w: int) -> "Model":
        """Deepest child whose pinned bits match w."""
        for c in self.children:
            if all(((w >> b) & 1) == v for b, v in c.pinned.items()):  # type: ignore[attr-defined]
                return c.route(w)
        return self

    def predict(self, w: int) -> str | None:
        m = self.route(w)
        a = {gi: group_value(w, g.bits) for gi, g in enumerate(m.groups)}
        for b, v in m.fixed.items():
            if ((w >> b) & 1) != v:
                return None
        return m.render(a)

    def word_for(self, assign: dict[int, int]) -> int:
        """seed word with groups set to the given values (by group index)."""
        w = self.seed
        for gi, v in assign.items():
            for k, b in enumerate(self.groups[gi].bits):
                w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
        return w

    def render(self, assign: dict[int, int]) -> str | None:
        """Model prediction for the given group values (others at seed)."""
        pieces = list(self.skel)
        repl = []  # (i, j, text)
        for gi, g in enumerate(self.groups):
            v = (
                0
                if getattr(g, "literal", False)
                else assign.get(gi, group_value(self.seed, g.bits))
            )
            texts = seg_texts(g, v)
            if texts is None:
                return None
            for (i, j), t in zip(g.segments, texts):
                repl.append((i, j, getattr(g, "slot", 0), t))
        repl.sort(key=lambda r: (r[0], r[1], r[2]))
        out, pos = [], 0
        for i, j, _slot, t in repl:
            out.extend(pieces[pos:i])
            if t:
                out.append(t)
            pos = max(pos, j)
        out.extend(pieces[pos:])
        return join_atoms(out)


def group_value(w: int, bits: list[int]) -> int:
    return sum(((w >> b) & 1) << k for k, b in enumerate(bits))


def seg_texts(g: Group, v: int):
    if g.numeric is not None:
        return [fmt_numeric(g.numeric, v)]
    if v in g.rejected:
        return None
    return g.values.get(v)


def nvfloat(bits: int, kind: str) -> str:
    """nvdisasm's rendering of an IEEE value given its bit pattern."""
    import math
    import struct

    if kind == "f32":
        x = struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]
    elif kind == "f16":
        x = struct.unpack("<e", struct.pack("<H", bits & 0xFFFF))[0]
    else:
        x = struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]
    if math.isnan(x):
        return ("-" if math.copysign(1, x) < 0 else "+") + "QNAN "
    if math.isinf(x):
        return ("-" if x < 0 else "+") + "INF "
    if x == 0:
        return "-0.0 " if math.copysign(1, x) < 0 else "0"
    if abs(x) >= 1e9:
        return format(x, ".20e")
    return format(x, ".20g")


def fmt_numeric(rule: dict, v: int) -> str:
    # special-value spellings, a printed prefix and a zero's own text are
    # what the 64-bit (sm_5x/6x) probe records (R2P's elided 0xffff, the
    # ", " before an optional operand, [RZ] for a zero offset)
    if v in rule.get("special", {}):
        return rule["special"][v]
    if rule.get("prefix"):
        return rule["prefix"] + fmt_numeric(
            {k: x for k, x in rule.items() if k not in ("prefix", "special")}, v
        )
    if rule.get("float"):
        return nvfloat(v << rule["shift"], rule["float"])
    n = len(rule["bits"]) if "bits" in rule else rule["width"]
    x = v
    if rule["signed"] and x >= 1 << (n - 1):
        x -= 1 << n
    x = x * rule["scale"] + rule.get("bias", 0)
    if rule.get("pcrel"):
        return "\u00a7" + ("-" if x < 0 else "") + "0x%x" % abs(x)
    if x == 0 and rule.get("zero_empty"):
        return ""
    if x == 0 and "zero_text" in rule:
        return rule["zero_text"]
    if rule.get("style") == "dec":
        body = str(abs(x))
    else:
        body = "0x%x" % abs(x)
    plus = rule.get("plus")
    sign = "-" if x < 0 else ("+" if plus else "")
    if plus == 2:
        sign = "+" + ("-" if x < 0 else "")
    return sign + body


def join_atoms(parts: list[str]) -> str:
    return "".join(parts)


def canon(t: str) -> str:
    return re.sub(r"\s+", "", strip_guard(t))


def align(seed_atoms: list[str], other: list[str]):
    """opcodes (tag, i1, i2, j1, j2) of seed -> other at atom level."""
    sm = difflib.SequenceMatcher(a=seed_atoms, b=other, autojunk=False)
    return [op for op in sm.get_opcodes() if op[0] != "equal"]


def _subseq(a: tuple, b: tuple) -> bool:
    it = iter(b)
    return all(x in it for x in a)


def optional_operand(k0: tuple, k1: tuple) -> bool:
    """Two renderings differ only by operands one of them omits (nvdisasm
    leaves out a PT predicate output, for instance): the bits are a field
    with an optional operand, not part of the form's identity."""
    (m0, o0), (m1, o1) = k0, k1
    if m0 != m1 or len(o0) == len(o1):
        return False
    return _subseq(o0, o1) if len(o0) < len(o1) else _subseq(o1, o0)


def needs_reprobe(m: Model) -> bool:
    """m holds a bit fixed whose flip only adds or drops an operand: it was
    probed before optional operands were recognised."""
    if not m.text:
        return False
    k0 = kinds(m.text)
    pinned = getattr(m, "pinned", {})
    bits = [b for b in m.fixed if b not in pinned]
    res = nv.decode(m.arch, [m.seed ^ (1 << b) for b in bits])
    for k, t in res:
        if (
            k == "ok"
            and "INVALID" not in t
            and optional_operand(k0, kinds(strip_guard(t)))
        ):
            return True
    return any(needs_reprobe(c) for c in m.children)


def probe(
    arch: int,
    seed: int,
    width: int,
    guard_bits: list[int],
    pinned: dict[int, int] | None = None,
) -> Model:
    t0k, t0 = nv.decode(arch, [seed])[0]
    if t0k != "ok":
        raise ValueError(f"seed not accepted: {t0k} {t0}")
    t0 = strip_guard(t0)
    a0 = atoms(t0)
    k0 = kinds(t0)
    pinned = dict(pinned or {})
    sched = (
        list(range(105, 122)) if width == 128 else []
    )  # stall/yield/barriers: never printed
    bits = [
        b
        for b in range(width)
        if b not in guard_bits and b not in pinned and b not in sched
    ]
    flips = [seed ^ (1 << b) for b in bits]
    res = nv.decode(arch, flips)
    fixed, ignored, live = {}, [], {}
    for b, (k, t) in zip(bits, res):
        if k != "ok":
            fixed[b] = (seed >> b) & 1
            continue
        t = strip_guard(t)
        if canon(t) == canon(t0):
            ignored.append(b)
            continue
        if (
            (kinds(t) != k0 and not optional_operand(k0, kinds(t)))
            or ("?PM" in t and "?PM" not in t0)
            or mode_flip(t0, t)
        ):
            # (a trailing ?PMn: hint bits 102-103 that compilers never set)
            fixed[b] = (seed >> b) & 1
            continue
        live[b] = align(a0, atoms(t))
    # group bits whose changed seed-atom ranges touch
    spans = {b: [(i1, i2) for _, i1, i2, _, _ in ops] for b, ops in live.items()}
    parent = {b: b for b in live}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def touch(s1, s2):
        for r1 in s1:
            for r2 in s2:
                if ranges_touch(r1, r2):
                    return True
        return False

    def grouping(lb):
        for b in lb:
            parent[b] = b
        for x, y in itertools.combinations(lb, 2):
            if touch(spans[x], spans[y]):
                parent[find(x)] = find(y)
        gb: dict[int, list[int]] = {}
        for b in lb:
            gb.setdefault(find(b), []).append(b)
        return gb

    lb = sorted(live)
    groups_bits = grouping(lb)
    # A bit that moves two separate places of the text can chain fields into
    # one group too wide to enumerate (REDG's bit 91 turns desc[URx][Ra] into
    # [Ra+URx] and moves the cache modifiers).  Pin such bridge bits instead:
    # this form keeps the seed's value, and a child form is probed for each
    # other value.
    bridges: list[int] = []
    for gb in groups_bits.values():
        if len(gb) <= ENUM_LIMIT:
            continue
        br = [
            b
            for b in gb
            if len(spans[b]) >= 2
            and not all(
                ranges_touch(r1, r2) for r1 in spans[b] for r2 in spans[b] if r1 != r2
            )
        ]
        if 1 <= len(br) <= 2:
            bridges += br
    if bridges:
        for b in bridges:
            fixed[b] = (seed >> b) & 1
        lb = [b for b in lb if b not in bridges]
        groups_bits = grouping(lb)
    fixed.update(pinned)
    ignored = sorted(ignored + sched)
    m = Model(arch, seed, t0, a0, fixed, ignored, [])
    m.width, m.guard_bits = width, guard_bits  # type: ignore[attr-defined]
    m.pinned = pinned  # type: ignore[attr-defined]
    for gb in sorted(groups_bits.values()):
        m.groups.append(Group(bits=sorted(gb)))
    fill_groups(m)
    factor_groups(m)
    for mb in m.__dict__.get("mode_bits", []):
        sv = group_value(seed, mb)
        for v in range(1 << len(mb)):
            if v == sv:
                continue
            seed2 = seed
            for k, b in enumerate(mb):
                seed2 = (seed2 & ~(1 << b)) | (((v >> k) & 1) << b)
            pins = dict(pinned)
            pins.update({b: (v >> k) & 1 for k, b in enumerate(mb)})
            try:
                m.children.append(child_probe(arch, seed2, width, guard_bits, pins))
                m.notes.append(f"mode: bits {mb} = {v} -> '{m.children[-1].text}'")
            except ValueError:
                pass
    for g in m.groups:
        for v in getattr(g, "exceptions", []):
            seed2 = m.seed
            for k, b in enumerate(g.bits):
                seed2 = (seed2 & ~(1 << b)) | (((v >> k) & 1) << b)
            pins = dict(pinned)
            pins.update({b: (v >> k) & 1 for k, b in enumerate(g.bits)})
            if len(pins) > 48:
                continue
            try:
                m.children.append(child_probe(arch, seed2, width, guard_bits, pins))
                m.notes.append(f"alias: bits {g.bits} = {v} -> '{m.children[-1].text}'")
            except ValueError:
                pass
    for v in range(1, 1 << len(bridges)):
        seed2, pins = m.seed, dict(pinned)
        for k, b in enumerate(bridges):
            bit = ((seed >> b) & 1) ^ ((v >> k) & 1)
            seed2 = (seed2 & ~(1 << b)) | (bit << b)
            pins[b] = bit
        try:
            m.children.append(child_probe(arch, seed2, width, guard_bits, pins))
            m.notes.append(f"bridge: bits {bridges} -> '{m.children[-1].text}'")
        except ValueError:
            pass
    return m


def child_probe(
    arch: int, seed: int, width: int, guard_bits: list[int], pins: dict[int, int]
) -> Model:
    """A child form, probed again from a generic seed when the first does not
    verify: a child pinned at RZ whose seed offset is 0 prints `[RZ]`, which
    hides that a non-zero offset prints alone, unsigned (`[0x2c8cd0]`)."""
    c = probe(arch, seed, width, guard_bits, pins)
    bad = exactness_failures(verify(c, 48, special=True))
    if not bad:
        return c
    w2 = dense_seed(c)
    if w2 is None or nv.decode(arch, [w2])[0][0] != "ok":
        return c
    try:
        c2 = probe(arch, w2, width, guard_bits, pins)
    except ValueError:
        return c
    return c2 if len(exactness_failures(verify(c2, 48, special=True))) < len(bad) else c


def ranges_touch(r1, r2) -> bool:
    (a1, a2), (b1, b2) = r1, r2
    if a1 == a2 and b1 == b2:
        return a1 == b1
    if a1 == a2:
        return b1 < a1 < b2
    if b1 == b2:
        return a1 < b1 < a2
    return max(a1, b1) < min(a2, b2)


def factor_group(g: Group):
    """Split a dotted-modifier group into independent slots.  Returns a list
    of new groups (in display order) or None if the split does not reproduce
    every observed value exactly."""
    if g.numeric is not None or len(g.segments) != 1 or len(g.values) < 16:
        g.factor_fail = "line 5"  # type: ignore[attr-defined]
        return None
    toks = {}
    for v, (sg,) in g.values.items():
        if sg and not sg.startswith("."):
            g.factor_fail = "line 9"  # type: ignore[attr-defined]
            return None
        toks[v] = [t for t in sg.split(".") if t] if sg else []
    if any(len(set(t)) != len(t) for t in toks.values()):
        g.factor_fail = "line 12"  # type: ignore[attr-defined]
        return None
    n = len(g.bits)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    owner: dict[str, int] = {}
    for k in range(n):
        for v, tv in toks.items():
            u = v ^ (1 << k)
            if u not in toks:
                continue
            for t in set(tv) ^ set(toks[u]):
                if t in owner:
                    parent[find(k)] = find(owner[t])
                else:
                    owner[t] = k
    subs: dict[int, list[int]] = {}
    for k in range(n):
        subs.setdefault(find(k), []).append(k)
    if len(subs) < 2:
        g.factor_fail = "line 37"  # type: ignore[attr-defined]
        return None
    tok_sub = {t: find(k) for t, k in owner.items()}
    # global token order
    order: list[str] = []
    after: dict[str, set] = {}
    for tv in toks.values():
        for i, a in enumerate(tv):
            after.setdefault(a, set()).update(tv[i + 1 :])
    alltok = sorted(after)
    for a in alltok:
        if a in after.get(a, set()):
            g.factor_fail = "line 48"  # type: ignore[attr-defined]
            return None
    remaining = set(alltok)
    while remaining:
        free = [
            a for a in remaining if not any(a in after[b] for b in remaining if b != a)
        ]
        if not free:
            g.factor_fail = "line 53"  # type: ignore[attr-defined]
            return None
        free.sort()
        order.append(free[0])
        remaining.discard(free[0])
    # runs of consecutive tokens owned by the same sub-group (constants own -1)
    runs: list[tuple[int, list[str]]] = []
    for t in order:
        o = tok_sub.get(t, -1)
        if runs and runs[-1][0] == o:
            runs[-1][1].append(t)
        else:
            runs.append((o, [t]))

    # per sub-group value -> per-run text
    def sub_value(v, ks):
        return sum(((v >> k) & 1) << i for i, k in enumerate(ks))

    new_groups = []
    tables: dict[int, dict[int, list[str]]] = {}
    for root, ks in subs.items():
        tables[root] = {}
        for v, tv in toks.items():
            x = sub_value(v, ks)
            per_run = [
                ".".join(t for t in tv if tok_sub.get(t) == root and t in rt)
                for o, rt in runs
                if o == root
            ]
            per_run = [("." + s_) if s_ else "" for s_ in per_run]
            if x in tables[root] and tables[root][x] != per_run:
                g.factor_fail = "line 79"  # type: ignore[attr-defined]
                return None
            tables[root][x] = per_run
    # constants must be present in every value
    const = [t for t in order if tok_sub.get(t, -1) == -1]
    for tv in toks.values():
        if [t for t in tv if t in const] != const:
            g.factor_fail = "line 85"  # type: ignore[attr-defined]
            return None
    # verify reconstruction
    for v, tv in toks.items():
        parts = []
        idx = {root: 0 for root in subs}
        for o, rt in runs:
            if o == -1:
                parts.append("." + ".".join(rt))
            else:
                parts.append(tables[o][sub_value(v, subs[o])][idx[o]])
                idx[o] += 1
        if "".join(parts) != g.values[v][0]:
            g.factor_fail = "line 97"  # type: ignore[attr-defined]
            return None
    # build groups; constants become a degenerate run handled as literal text
    seq = 0
    for o, rt in runs:
        seq += 1
        if o == -1:
            cg = Group(bits=[])
            cg.values = {0: ["." + ".".join(rt)]}
            cg.segments = list(g.segments)
            cg.slot = seq  # type: ignore[attr-defined]
            cg.literal = True  # type: ignore[attr-defined]
            new_groups.append(cg)
    for root, ks in subs.items():
        bits = [g.bits[k] for k in ks]
        nruns = sum(1 for o, _ in runs if o == root)
        run_pos = [i for i, (o, _) in enumerate(runs) if o == root]
        for r_i in range(nruns):
            ng = Group(bits=bits)
            ng.values = {x: [tables[root][x][r_i]] for x in tables[root]}
            ng.rejected = set(range(1 << len(bits))) - set(ng.values)
            ng.segments = list(g.segments)
            ng.slot = run_pos[r_i] + 1  # type: ignore[attr-defined]
            new_groups.append(ng)
    new_groups.sort(key=lambda x: x.slot)  # type: ignore[attr-defined]
    return new_groups


def split_by_segment(g: Group):
    """A group that drives several segments: one projection group per segment,
    over just the bits that influence it.  None unless exact."""
    if g.numeric is not None or len(g.segments) < 2 or len(g.values) < 16:
        return None
    n = len(g.bits)
    out = []
    for k in range(len(g.segments)):
        infl = set()
        for v, segs in g.values.items():
            for i in range(n):
                u = v ^ (1 << i)
                if u in g.values and g.values[u][k] != segs[k]:
                    infl.add(i)
        ks = sorted(infl)
        table: dict[int, str] = {}
        for v, segs in g.values.items():
            x = sum(((v >> i) & 1) << j for j, i in enumerate(ks))
            if x in table and table[x] != segs[k]:
                return None
            table[x] = segs[k]
        if not ks:
            # constant segment: becomes literal text
            ng = Group(bits=[])
            ng.values = {0: [next(iter(table.values()))]}
            ng.literal = True  # type: ignore[attr-defined]
        else:
            ng = Group(bits=[g.bits[i] for i in ks])
            ng.values = {x: [t] for x, t in table.items()}
            ng.rejected = set(range(1 << len(ks))) - set(table)
        ng.segments = [g.segments[k]]
        ng.slot = getattr(g, "slot", 0)  # type: ignore[attr-defined]
        out.append(ng)
    return out


NUM_TEXT = re.compile(r"^[+-]?-?(0x[0-9a-f]+|\d+)?$")


def numericize(g: Group) -> None:
    """Small enumerated group whose every value prints as a number: give it
    the numeric rule that reproduces the whole table, so it can export a value."""
    if (
        g.numeric is not None
        or getattr(g, "literal", False)
        or not g.bits
        or len(g.segments) != 1
    ):
        return
    if not g.values or not all(
        NUM_TEXT.match(v[0]) or re.search(r"e[+-]\d|\.\d|INF|NAN", v[0])
        for v in g.values.values()
    ):
        return
    if all(v[0] == "" for v in g.values.values()):
        return
    if g.rejected and len(g.rejected) * 4 > (1 << len(g.bits)):
        return
    n = len(g.bits)
    for signed in (False, True):
        for scale in (1, 2, 4, 8, 16, 32, 64, 128):
            for style in ("hex", "dec"):
                for plus in (0, 1, 2):
                    for zero_empty in (False, True):
                        rule = {
                            "width": n,
                            "signed": signed,
                            "scale": scale,
                            "style": style,
                            "plus": plus,
                            "zero_empty": zero_empty,
                        }
                        if all(
                            fmt_numeric(rule, v) == t[0] for v, t in g.values.items()
                        ):
                            g.numeric = rule
                            g.values = {}
                            return


def numeric_aliases(m: Model, depth: int = 0) -> int:
    """Numeric fields whose special values (0, 1, powers of two, all-ones)
    change the rendering elsewhere (IMAD.SHL for a power-of-two multiplier,
    IMAD.MOV ...): split each such value off as a pinned child."""
    if depth > 2:
        return 0
    added = 0

    def setv(w, bits, v):
        for k, b in enumerate(bits):
            w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
        return w

    # values of enumerated groups that print a zero register (RZ, URZ, PT):
    # a special number may only alias in combination with one of them
    # (IMAD.SHL needs the addend to be RZ)
    zeros = [
        (zg.bits, v)
        for zg in m.groups
        if zg.numeric is None and zg.bits and not getattr(zg, "literal", False)
        for v, segs in zg.values.items()
        if any(t in ("RZ", "URZ", "PT") for t in segs)
    ]
    # a register field sitting at RZ (or printing nothing) in the seed hides
    # how a special number prints next to a real register (a[R8] for offset
    # 0, but a[0x0] with RZ): try the special numbers with a real one too
    reals = []
    for zg in m.groups:
        if zg.numeric is not None or not zg.bits or getattr(zg, "literal", False):
            continue
        seg = zg.values.get(group_value(m.seed, zg.bits), [])
        regs = [
            v
            for v, segs in sorted(zg.values.items())
            if any(re.fullmatch(r"U?R\d+", t) for t in segs)
        ]
        if regs and (not any(seg) or any(t in ("RZ", "URZ") for t in seg)):
            reals.append((zg.bits, regs[len(regs) // 2]))
    # a zero register that changes the text for every value of a number
    # (RZ base + offset prints as a bare [offset]) is an alias of the register
    # alone: split it off before looking at special numbers
    for g in m.groups:
        if g.numeric is None or len(g.bits) < 8:
            continue
        r = 0x2A3C5 & ((1 << (len(g.bits) - 1)) - 1)
        tries = [(zb, zv, setv(setv(m.seed, g.bits, r), zb, zv)) for zb, zv in zeros]
        res = nv.decode(m.arch, [w for *_, w in tries])
        for (zb, zv, w), (k, t) in zip(tries, res):
            if k != "ok" or reserved(t):
                continue
            if any(all(((w >> b) & 1) == vv for b, vv in c.pinned.items()) for c in m.children):  # type: ignore[attr-defined]
                continue
            p = m.predict(w)
            if p is not None and canon(p) == canon(t):
                continue
            pins = dict(m.pinned)  # type: ignore[attr-defined]
            pins.update({b: (zv >> k_) & 1 for k_, b in enumerate(zb)})
            try:
                c = probe(m.arch, w, m.width, m.guard_bits, pins)  # type: ignore[attr-defined]
            except ValueError:
                continue
            numeric_aliases(c, depth + 1)
            m.children.append(c)
            m.notes.append(
                f"register alias: bits {zb[0]}..{zb[-1]} = {zv} -> '{c.text}'"
            )
            added += 1
    for g in m.groups:
        if g.numeric is None or not g.bits:
            continue
        n = len(g.bits)
        specials = sorted(special_values(n))
        cands = []  # (pins as {bit: value}, word)
        for v in specials:
            base = {b: (v >> k) & 1 for k, b in enumerate(g.bits)}
            cands.append((base, setv(m.seed, g.bits, v)))
            for zb, zv in zeros:
                pz = dict(base)
                pz.update({b: (zv >> k) & 1 for k, b in enumerate(zb)})
                cands.append((pz, setv(setv(m.seed, g.bits, v), zb, zv)))
            for rb, rv in reals:
                cands.append((dict(base), setv(setv(m.seed, g.bits, v), rb, rv)))
        res = nv.decode(m.arch, [w for _, w in cands])
        for (pv, w), (k, t) in zip(cands, res):
            if k != "ok" or reserved(t):
                continue
            if any(all(((w >> b) & 1) == vv for b, vv in c.pinned.items()) for c in m.children):  # type: ignore[attr-defined]
                continue
            p = m.predict(w)
            if p is not None and canon(p) == canon(t):
                continue
            v = group_value(w, g.bits)
            pins = dict(m.pinned)  # type: ignore[attr-defined]
            pins.update(pv)
            try:
                c = probe(m.arch, w, m.width, m.guard_bits, pins)  # type: ignore[attr-defined]
            except ValueError:
                continue
            numeric_aliases(c, depth + 1)
            m.children.append(c)
            m.notes.append(
                f"numeric alias: bits {g.bits[0]}..{g.bits[-1]} = {v:#x} -> '{c.text}'"
            )
            added += 1
    for c in list(m.children):
        added += numeric_aliases(c, depth + 1) if depth + 1 <= 2 else 0
    return added


def refit(m: Model) -> None:
    """Wide groups that no numeric rule fitted when probed: try again with the
    current rule set (floats, PC-relative)."""
    for g in m.groups:
        if (
            g.numeric is None
            and len(g.bits) > ENUM_LIMIT
            and not getattr(g, "literal", False)
        ):
            g.values, g.rejected = {}, set()
            if hasattr(g, "unfit"):
                del g.unfit
            fit_numeric(m, g)
    for c in m.children:
        refit(c)


def dedupe_tokens(m: Model) -> None:
    """Two groups printing the same modifier token at the same gap (nvdisasm
    prints it once, e.g. .U32): enumerate them jointly."""
    for _ in range(4):
        pair = None
        enum = [
            g
            for g in m.groups
            if g.numeric is None
            and g.bits
            and not getattr(g, "literal", False)
            and len(g.segments) == 1
        ]
        for gx, gy in itertools.combinations(enum, 2):
            if gx.segments != gy.segments:
                continue
            tx = {t for v in gx.values.values() for t in v[0].split(".") if t}
            ty = {t for v in gy.values.values() for t in v[0].split(".") if t}
            if tx & ty and len(set(gx.bits) | set(gy.bits)) <= ENUM_LIMIT:
                pair = (gx, gy)
                break
        if pair is None:
            break
        gx, gy = pair
        j = Group(bits=sorted(set(gx.bits) | set(gy.bits)))
        m.groups = [g for g in m.groups if g is not gx and g is not gy] + [j]
        enumerate_group(m, j)
        m.notes.append(
            f"joint enumeration of {gx.bits} + {gy.bits} (shared modifier token)"
        )
    for c in m.children:
        dedupe_tokens(c)


def interact_merge(m: Model, max_bits: int = 10) -> int:
    """Small enumerated groups whose joint rendering is not the composition of
    their separate renderings: enumerate them jointly."""
    merged = 0
    for _ in range(6):
        enum = [
            g
            for g in m.groups
            if g.numeric is None
            and g.bits
            and not getattr(g, "literal", False)
            and len(g.bits) <= 6
            and g.values
        ]
        found = None
        for gx, gy in itertools.combinations(enum, 2):
            if len(set(gx.bits) | set(gy.bits)) > max_bits:
                continue
            xs, ys = sorted(gx.values)[:16], sorted(gy.values)[:16]
            words, assigns = [], []
            gi_x, gi_y = m.groups.index(gx), m.groups.index(gy)
            for a in xs:
                for b in ys:
                    words.append(m.word_for({gi_x: a, gi_y: b}))
                    assigns.append((a, b))
            res = nv.decode(m.arch, words)
            for w, (k, t) in zip(words, res):
                if k != "ok" or reserved(t):
                    continue
                p = m.predict(w)
                if p is None or canon(p) != canon(t):
                    found = (gx, gy)
                    break
            if found:
                break
        if not found:
            break
        gx, gy = found
        j = Group(bits=sorted(set(gx.bits) | set(gy.bits)))
        m.groups = [g for g in m.groups if g is not gx and g is not gy] + [j]
        enumerate_group(m, j)
        m.notes.append(f"interacting groups {gx.bits} + {gy.bits} enumerated jointly")
        merged += 1
    for c in m.children:
        merged += interact_merge(c, max_bits)
    return merged


def _ranges(bits):
    out = []
    for i, b in enumerate(bits):
        if out and b == bits[out[-1][-1]] + 1:
            out[-1].append(i)
        else:
            out.append([i])
    return out  # lists of indices into bits, one per contiguous run


def split_ranges(g: Group):
    """Single-segment enumerated group over several bit runs whose text is the
    concatenation of each run's own text: one group per run (contiguous, so
    it can be a name list).  None unless exact for every observed value."""
    if (
        g.numeric is not None
        or getattr(g, "literal", False)
        or len(g.segments) != 1
        or not g.values
    ):
        return None
    runs = _ranges(g.bits)
    if len(runs) < 2:
        return None
    A, B = runs[0], [i for r in runs[1:] for i in r]

    def proj(v, idx):
        return sum(((v >> i) & 1) << j for j, i in enumerate(idx))

    vals = {v: segs[0] for v, segs in g.values.items()}
    base = [v for v, t in vals.items() if t == ""]
    if not base:
        return None
    v0 = base[0]
    a0, b0 = proj(v0, A), proj(v0, B)
    hA, hB = {}, {}
    for v, t in vals.items():
        if proj(v, B) == b0:
            hA[proj(v, A)] = t
        if proj(v, A) == a0:
            hB[proj(v, B)] = t
    for order in ("AB", "BA"):
        ok = True
        for v, t in vals.items():
            a, b = proj(v, A), proj(v, B)
            if a not in hA or b not in hB:
                ok = False
                break
            if (hA[a] + hB[b] if order == "AB" else hB[b] + hA[a]) != t:
                ok = False
                break
        if not ok:
            continue
        out = []
        for idx, h, slot in ((A, hA, 0), (B, hB, 1)):
            ng = Group(bits=[g.bits[i] for i in idx])
            ng.values = {x: [t] for x, t in h.items()}
            ng.rejected = set(range(1 << len(idx))) - set(h)
            ng.segments = list(g.segments)
            ng.slot = getattr(g, "slot", 0) * 10 + (slot if order == "AB" else 1 - slot)  # type: ignore[attr-defined]
            out.append(ng)
        res = []
        for ng in out:
            r = split_ranges(ng)
            res.extend(r if r else [ng])
        return res
    return None


def post(m: Model) -> None:
    """Re-run splitting/factoring on a (possibly unpickled) model tree."""
    factor_groups(m)
    # non-contiguous groups whose text concatenates per bit run (register +
    # abs/neg + .reuse): one contiguous group per run, so each can be a field
    out = []
    for g in m.groups:
        r = split_ranges(g)
        out.extend(r if r else [g])
    m.groups = out
    for g in m.groups:
        numericize(g)
    for c in m.children:
        post(c)


def factor_groups(m: Model) -> None:
    pre = []
    for g in m.groups:
        sp = split_by_segment(g)
        if sp is None:
            pre.append(g)
        else:
            m.notes.append(
                f"split {len(g.values)}-value group {g.bits} into {len(sp)} per-segment groups"
            )
            pre.extend(sp)
    m.groups = pre
    out = []
    for g in m.groups:
        f = factor_group(g)
        if f is None:
            out.append(g)
        else:
            m.notes.append(
                f"factored {len(g.values)}-value group {g.bits} into {len(f)} slots"
            )
            out.extend(f)
    m.groups = out


def concat_ok(m: Model, gx: Group, gy: Group) -> bool:
    """Two groups inserting at the same gap: does nvdisasm print
    seg_x + seg_y (or seg_y + seg_x) for every joint value?  If so give them
    slot numbers and keep them apart."""
    if gx.numeric is not None or gy.numeric is not None:
        return False
    sx = [s_ for s_ in gx.segments if s_[0] == s_[1]]
    sy = [s_ for s_ in gy.segments if s_[0] == s_[1]]
    shared = [a for a in sx if a in sy]
    if len(shared) != 1 or len(gx.values) * len(gy.values) > 4096:
        return False
    gap = shared[0]
    ix, iy = gx.segments.index(gap), gy.segments.index(gap)
    pairs = [(a, b) for a in gx.values for b in gy.values]
    words = []
    for a, b in pairs:
        w = m.seed
        for k, bit in enumerate(gx.bits):
            w = (w & ~(1 << bit)) | (((a >> k) & 1) << bit)
        for k, bit in enumerate(gy.bits):
            w = (w & ~(1 << bit)) | (((b >> k) & 1) << bit)
        words.append(w)
    res = nv.decode(m.arch, words)
    ok_xy = ok_yx = True
    for (a, b), (k, t) in zip(pairs, res):
        if k != "ok" or reserved(t):
            continue
        sx_, sy_ = gx.values[a][ix], gy.values[b][iy]
        at = atoms(strip_guard(t))
        # text at the gap: seed atoms before gap[0] and from gap[1] stay put
        pre, post = "".join(m.skel[: gap[0]]), "".join(m.skel[gap[1] :])
        full = "".join(at)
        if not (full.startswith(pre) and full.endswith(post)):
            # other segments of x/y moved too; compare via render instead
            pass
        mid_xy = sx_ + sy_
        mid_yx = sy_ + sx_
        if mid_xy not in full:
            ok_xy = False
        if mid_yx not in full:
            ok_yx = False
        if not ok_xy and not ok_yx:
            return False
    if ok_xy:
        gx.slot, gy.slot = 1, 2  # type: ignore[attr-defined]
    else:
        gx.slot, gy.slot = 2, 1  # type: ignore[attr-defined]
    gx.cohabit = getattr(gx, "cohabit", set()) | {id(gy)}  # type: ignore[attr-defined]
    gy.cohabit = getattr(gy, "cohabit", set()) | {id(gx)}  # type: ignore[attr-defined]
    m.notes.append(f"groups {gx.bits} and {gy.bits} concatenate at gap {gap}")
    return True


def fill_groups(m: Model) -> None:
    for _ in range(8):
        for g in m.groups:
            if g.values or g.numeric is not None or g.rejected:
                continue
            if len(g.bits) >= 9:
                fit_numeric(m, g)
                if g.numeric is not None:
                    continue
                g.values, g.rejected = {}, set()
                if split_mode_bits(m, g):
                    continue
            if len(g.bits) <= ENUM_LIMIT:
                enumerate_group(m, g)
            elif g.numeric is None and not hasattr(g, "unfit"):
                fit_numeric(m, g)
        clash = None
        for x, y in itertools.combinations(range(len(m.groups)), 2):
            if id(m.groups[y]) in getattr(m.groups[x], "cohabit", set()):
                continue
            if any(
                ranges_touch(a, b) or a == b
                for a in m.groups[x].segments
                for b in m.groups[y].segments
            ):
                clash = (x, y)
                break
        if clash is None:
            return
        x, y = clash
        if concat_ok(m, m.groups[x], m.groups[y]):
            continue
        gx, gy = m.groups[x], m.groups[y]
        small, wide = (gx, gy) if len(gx.bits) <= len(gy.bits) else (gy, gx)
        if len(small.bits) <= 2 and len(wide.bits) >= 9:
            # a mode bit that reshapes a wide field's text (an optional
            # +URx inside an address): pin it at the seed value and probe each
            # other value as its own child form, rather than enumerating the
            # wide field jointly with it
            for b in small.bits:
                m.fixed[b] = (m.seed >> b) & 1
            m.__dict__.setdefault("mode_bits", []).append(list(small.bits))
            m.groups = [g for g in m.groups if g is not small]
            wide.values, wide.rejected, wide.numeric = {}, set(), None
            if hasattr(wide, "unfit"):
                del wide.unfit
            m.notes.append(
                f"mode bits {small.bits} pinned; wide group {wide.bits} refitted"
            )
            continue
        merged = Group(bits=sorted(set(m.groups[x].bits) | set(m.groups[y].bits)))
        m.notes.append(
            f"merged interacting groups {m.groups[x].bits} + {m.groups[y].bits}"
        )
        m.groups = [g for i, g in enumerate(m.groups) if i not in clash] + [merged]
    m.notes.append("group merging did not settle")


def split_mode_bits(m: Model, g: Group) -> bool:
    """A wide group made of one long run plus one or two stray bits that
    reshape its text (bit 91 adding +URx to an address): pin the stray bits
    as mode bits and refit the run alone.  True when it fits."""
    bs = sorted(g.bits)
    runs, cur = [], [bs[0]]
    for b in bs[1:]:
        if b == cur[-1] + 1:
            cur.append(b)
        else:
            runs.append(cur)
            cur = [b]
    runs.append(cur)
    # the number may itself be split (RET's target: bits 16-23 and 34-81),
    # so every run longer than two bits stays in it
    main = [b for r in runs if len(r) > 2 for b in r]
    stray = [b for b in bs if b not in main]
    if len(main) < 8 or not stray or len(stray) > 2:
        return False
    trial = Group(bits=list(main))
    fit_numeric(m, trial)
    if trial.numeric is None:
        return _split_runs(m, g, runs, stray)
    for b in stray:
        m.fixed[b] = (m.seed >> b) & 1
    m.__dict__.setdefault("mode_bits", []).append(stray)
    g.bits, g.numeric, g.segments = trial.bits, trial.numeric, trial.segments
    g.values, g.rejected = {}, set()
    m.notes.append(f"mode bits {stray} pinned; bits {main[0]}..{main[-1]} are numeric")
    return True


def _split_runs(m: Model, g: Group, runs, stray) -> bool:
    """With the stray bits pinned, each run may be a field of its own (LDGSTS's
    bits 9 and 76 choose desc[URx][Ra] and chain the uniform register in bits
    64-69 to the offset in bits 32-43): fit or enumerate the runs apart.  True
    when every run is."""
    saved = dict(m.fixed)
    for b in stray:
        m.fixed[b] = (m.seed >> b) & 1
    parts = []
    for r in (r for r in runs if len(r) > 2):
        p_ = Group(bits=list(r))
        if len(r) >= 9:
            fit_numeric(m, p_)
        if p_.numeric is None:
            if len(r) > ENUM_LIMIT:
                break
            p_.values, p_.rejected = {}, set()
            enumerate_group(m, p_)
            if not p_.values:
                break
        parts.append(p_)
    else:
        if len(parts) >= 2:
            m.__dict__.setdefault("mode_bits", []).append(stray)
            g.__dict__.update(parts[0].__dict__)
            m.groups.extend(parts[1:])
            m.notes.append(
                f"mode bits {stray} pinned; runs {[r[0] for r in runs if len(r) > 2]} are fields of their own"
            )
            return True
    m.fixed.clear()
    m.fixed.update(saved)
    return False


def enumerate_group(m: Model, g: Group) -> None:
    n = len(g.bits)
    words = []
    for v in range(1 << n):
        w = m.seed
        for k, b in enumerate(g.bits):
            w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
        words.append(w)
    res = nv.decode(m.arch, words)
    texts = {}
    for v, (k, t) in enumerate(res):
        if k != "ok" or reserved(t):
            g.rejected.add(v)
            continue
        texts[v] = atoms(strip_guard(t))
    foot = {}
    for v, at in texts.items():
        fp = set()
        for _, i1, i2, _, _ in align(m.skel, at):
            fp.update(("a", k) for k in range(i1, i2))
            if i1 == i2:
                fp.add(("g", i1))
        foot[v] = fp
    # positions most values touch; values reaching beyond them are aliases
    n = len(texts)
    count: dict = {}
    for fp in foot.values():
        for p_ in fp:
            count[p_] = count.get(p_, 0) + 1
    core = {p_ for p_, c in count.items() if c * 4 >= n}
    if n >= 8:
        exc = [v for v, fp in foot.items() if not fp <= core]
        if len(exc) * 8 <= n:
            for v in exc:
                texts.pop(v)
                g.rejected.add(v)
            g.exceptions = exc  # type: ignore[attr-defined]
    own = set()
    for v, at in texts.items():
        for _, i1, i2, _, _ in align(m.skel, at):
            own.update(range(i1, i2))
    consts = [i for i in range(len(m.skel)) if i not in own]
    g.const_idx = consts  # type: ignore[attr-defined]

    def anchor(k):
        lo = consts[k - 1] + 1 if k > 0 else 0
        hi = consts[k] if k < len(consts) else len(m.skel)
        return (lo, hi)

    anchors = [anchor(k) for k in range(len(consts) + 1)]
    cskel = [m.skel[i] for i in consts]
    # the leftmost embedding of the constant atoms can pick the wrong one of
    # two equal atoms ('.' in I2F.F64.U64); when it does not even reproduce
    # the seed's own gaps, read each gap through the alignment instead
    leftmost_ok = split_on_constants(cskel, m.skel) == [
        "".join(m.skel[lo:hi]) for lo, hi in anchors
    ]

    def gaps_of(at):
        if leftmost_ok:
            return split_on_constants(cskel, at)
        return extract_segments(m.skel, at, anchors)

    per_value = {}
    for v, at in texts.items():
        gaps = gaps_of(at)
        if gaps is None:
            g.rejected.add(v)
            m.notes.append(
                f"group {g.bits}: value {v} does not keep the constant skeleton"
            )
            continue
        per_value[v] = gaps
    if not per_value:
        return
    ngap = len(next(iter(per_value.values())))
    live_gaps = [
        k for k in range(ngap) if len({pv[k] for pv in per_value.values()}) > 1
    ]

    g.segments = [anchor(k) for k in live_gaps]
    for v, pv in per_value.items():
        g.values[v] = [pv[k] for k in live_gaps]


def split_on_constants(consts: list[str], at: list[str]):
    """Leftmost embedding of `consts` as a subsequence of `at`; returns the
    len(consts)+1 gap strings, or None."""
    gaps, cur, j = [], [], 0
    for c in consts:
        while j < len(at) and at[j] != c:
            cur.append(at[j])
            j += 1
        if j == len(at):
            return None
        gaps.append("".join(cur))
        cur = []
        j += 1
    gaps.append("".join(at[j:]))
    return gaps


def extract_segments(skel, at, segs):
    """Given anchors in skel coordinates, read each segment's text out of `at`."""
    sm = difflib.SequenceMatcher(a=skel, b=at, autojunk=False)
    # map skel index -> at index for equal blocks
    amap = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                amap[i1 + k] = j1 + k
    out = []
    for i, j in segs:
        # the segment spans from after skel[i-1] to before skel[j]
        left = amap.get(i - 1, -1) + 1 if i > 0 else 0
        if j < len(skel):
            if j not in amap:
                return None
            right = amap[j]
        else:
            right = len(at)
        if i > 0 and (i - 1) not in amap:
            return None
        if right < left:
            return None
        out.append("".join(at[left:right]))
    return out


def special_values(n: int) -> set[int]:
    return {0, 1, (1 << n) - 1} | {1 << k for k in range(n)}


REUSE_BITS = (122, 123, 124)  # operand reuse hints of sources a, b, c


def add_hidden_reuse(m: Model) -> int:
    """Operand reuse hints the seed's own scheduling bits hide: with some
    yield/stall settings nvdisasm prints no `.reuse` at all, so the probe saw
    bits 122-124 change nothing.  Move the seed to compiler-like scheduling
    bits (never printed) and, where flipping a hint bit then inserts only
    `.reuse` after an operand, give it a group of its own.  Returns the
    number of hint bits added over the model tree."""
    n = sum(add_hidden_reuse(c) for c in m.children)
    if m.arch < 70 or getattr(m, "width", 128) != 128:
        return n
    hidden = [
        b
        for b in REUSE_BITS
        if b in m.ignored and all(b not in g.bits for g in m.groups)
    ]
    if not hidden:
        return n
    sched = ((1 << 17) - 1) << 105
    a = (m.seed & ~sched) | ((REAL_CTRL128 << 105) & sched)
    ws = [a] + [a ^ (1 << b) for b in hidden]
    res = nv.decode(m.arch, ws)
    k0, t0 = res[0]
    if k0 != "ok" or canon(strip_guard(t0)) != canon(m.text):
        return n
    added = []
    for b, (k, t) in zip(hidden, res[1:]):
        if k != "ok":
            continue
        ops = align(m.skel, atoms(strip_guard(t)))
        if (
            len(ops) == 1
            and ops[0][0] == "insert"
            and atoms(strip_guard(t))[ops[0][3] : ops[0][4]] == [".", "reuse"]
        ):
            i = ops[0][1]
            g = Group(bits=[b], values={0: [""], 1: [".reuse"]}, segments=[(i, i)])
            added.append(g)
    if added:
        m.seed = a
        for g in added:
            m.ignored = [x for x in m.ignored if x != g.bits[0]]
            m.groups.append(g)
        m.notes.append(f"reuse hints {[g.bits[0] for g in added]} shown")
    return n + len(added)


def pin_special_numbers(m: Model, root: Model | None = None) -> int:
    """A form probed from a seed whose number sits at a special value (0, 1, a
    power of two) may hold only at that value: IMAD.SHL shows 0x2, and the
    same word with 0x3 is a plain IMAD.  Each node's numeric groups at a
    special seed value are tried at generic values; where nvdisasm renders
    the node's own words differently from its prediction, the node keeps the
    seed's value as fixed bits.  Returns how many groups were pinned."""
    root = root or m
    n_pinned = 0
    for g in m.groups:
        if g.numeric is None or len(g.bits) < 4 or getattr(g, "literal", False):
            continue
        n = len(g.bits)
        v0 = group_value(m.seed, g.bits)
        if v0 not in special_values(n) or all(b in m.fixed for b in g.bits):
            continue
        mask = (1 << (n - 1)) - 1
        vals = [x & mask for x in (0x2A3C5, 0x13, 0x6D)]
        ws = []
        for x in vals:
            if x in special_values(n):
                continue
            w = m.seed
            for k, b in enumerate(g.bits):
                w = (w & ~(1 << b)) | (((x >> k) & 1) << b)
            ws.append(w)
        wrong = False
        for w, (k, t) in zip(ws, nv.decode(m.arch, ws)):
            if k != "ok" or "INVALID" in t or root.route(w) is not m:
                continue
            p = root.predict(w)
            if p is None or canon(p) != canon(t):
                wrong = True
                break
        if wrong:
            m.fixed.update({b: (v0 >> k) & 1 for k, b in enumerate(g.bits)})
            m.notes.append(f"bits {g.bits[0]}..{g.bits[-1]} hold only at {v0:#x}")
            n_pinned += 1
    for c in m.children:
        n_pinned += pin_special_numbers(c, root)
    return n_pinned


def dense_seed(m: Model, top: bool = False) -> int | None:
    """The seed made generic: every run of eight or more bits in a wide
    unfitted group, or in a numeric group sitting at a special value, is set
    to a value with several bits set, so no single flip reaches a special
    value (0, 1, a power of two) whose alias would merge the run with the
    mnemonic; and a register field at RZ/URZ is moved to a real register.
    With top, a wide number also gets its top bit set (a negative value
    shows whether the number is printed signed for every other field value).
    None when nothing changes."""
    w, hit = m.seed, False
    zero_regs = ("RZ", "URZ")
    for g in m.groups:
        if getattr(g, "literal", False) or not g.bits:
            continue
        sv = group_value(m.seed, g.bits)
        if g.numeric is None and g.values and len(g.bits) <= ENUM_LIMIT:
            # a zero register hides what other fields do to the operand
            # (the .64 / .U32 suffix of an address register)
            seg = g.values.get(sv, [])
            regs = sum(
                1
                for segs in g.values.values()
                if any(re.fullmatch(r"U?R\d+", t) for t in segs)
            )
            if any(t in zero_regs for t in seg) or (
                not any(seg) and regs * 2 > len(g.values)
            ):
                alt = [
                    v
                    for v, segs in sorted(g.values.items())
                    if v >= 8 and all(re.fullmatch(r"U?R\d+", t) for t in segs if t)
                ]
                if alt:
                    v = alt[len(alt) // 2]
                    for k, b in enumerate(g.bits):
                        w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
                    hit = True
            continue
        if g.numeric is not None and (
            len(g.bits) < 8 or (sv not in special_values(len(g.bits)) and not top)
        ):
            continue
        bs = sorted(g.bits)
        runs, cur = [], [bs[0]]
        for b in bs[1:]:
            if b == cur[-1] + 1:
                cur.append(b)
            else:
                runs.append(cur)
                cur = [b]
        runs.append(cur)
        for r in runs:
            # a six-bit uniform register at URZ next to an offset hides
            # whether it prints at all (LDGSTS's [R8.U32+UR4+0x10])
            if len(r) < (5 if g.numeric is None else 8):
                continue
            v = 0x2A3C5 & ((1 << (len(r) - 1)) - 1)
            if top and r is runs[-1]:
                v |= 1 << (len(r) - 1)
            for k, b in enumerate(r):
                w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
            hit = True
    return w if hit and w != m.seed else None


def fit_numeric(m: Model, g: Group) -> None:
    """Wide group whose single segment is a number: find sext/scale."""
    n = len(g.bits)
    rng = random.Random(m.seed ^ n)
    samples = (
        [1 << k for k in range(n)]
        + [rng.randrange(1 << n) for _ in range(48)]
        + [0, (1 << n) - 1]
    )
    words = []
    for v in samples:
        w = m.seed
        for k, b in enumerate(g.bits):
            w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
        words.append(w)
    res = nv.decode(m.arch, words)
    obs = {}
    for v, (k, t) in zip(samples, res):
        if k == "ok" and not reserved(t):
            obs[v] = atoms(strip_guard(t))
    if not obs:
        m.notes.append(f"group {g.bits}: wide group, nothing accepted")
        g.rejected = set(samples)
        return
    own = set()
    for at in obs.values():
        for _, i1, i2, _, _ in align(m.skel, at):
            own.update(range(i1, i2))
    consts = [i for i in range(len(m.skel)) if i not in own]
    vals, gapsets = {}, {}
    for v, at in obs.items():
        gaps = split_on_constants([m.skel[i] for i in consts], at)
        if gaps is not None:
            gapsets[v] = gaps
    if not gapsets:
        m.notes.append(f"group {g.bits}: wide group keeps no skeleton")
        return
    ngap = len(next(iter(gapsets.values())))
    live = [k for k in range(ngap) if len({gs[k] for gs in gapsets.values()}) > 1]
    if len(live) != 1:
        # special values (0, 1, powers of two, all-ones) may change the text
        # elsewhere (IMAD.MOV / .IADD / .SHL); fit the rule without them and
        # leave them to numeric_aliases, which splits each off as a child
        special = special_values(n)
        rest = {v: gs for v, gs in gapsets.items() if v not in special}
        live2 = [k for k in range(ngap) if len({gs[k] for gs in rest.values()}) > 1]
        if len(rest) >= 16 and len(live2) == 1:
            gapsets, live = rest, live2
    if len(live) != 1:
        m.notes.append(f"group {g.bits}: wide group drives {len(live)} segments")
        g.unfit = gapsets  # type: ignore[attr-defined]
        return
    k = live[0]
    lo = consts[k - 1] + 1 if k > 0 else 0
    hi = consts[k] if k < len(consts) else len(m.skel)
    g.segments = [(lo, hi)]
    vals = {v: gs[k] for v, gs in gapsets.items()}
    if vals and any(re.search(r"e[+-]\d|\.\d|INF|NAN", v_) for v_ in vals.values()):
        for kind, total in (("f32", 32), ("f64", 64), ("f16", 16)):
            for shift in sorted({0, total - n, total - n - 1, 12, 13, 44, 45}):
                if shift < 0 or shift + n > total:
                    continue
                rule = {
                    "width": n,
                    "float": kind,
                    "shift": shift,
                    "signed": False,
                    "scale": 1,
                }
                # zero, infinities and NaNs print with the sign another field
                # shows (-0.0, -INF): the bit pattern decides the kind, not them
                plain = {
                    v: s_
                    for v, s_ in vals.items()
                    if s_.strip().lstrip("+-") not in ("INF", "QNAN", "NAN", "0.0", "0")
                }
                if len(plain) >= 16 and all(
                    fmt_numeric(rule, v).strip() == s_.strip()
                    for v, s_ in plain.items()
                ):
                    g.numeric = rule
                    return
    if vals and all(v_.startswith("\u00a7") for v_ in vals.values()):

        def pv(t):
            t = t[1:]
            return -int(t[3:], 16) if t.startswith("-") else int(t, 16)

        for signed in (True, False):
            for scale in (1, 2, 4, 8, 16, 32, 64, 128):
                for bias in sorted({pv(vals[0]) if 0 in vals else 16, 16, 8, 0}):
                    rule = {
                        "width": n,
                        "signed": signed,
                        "scale": scale,
                        "bias": bias,
                        "pcrel": True,
                    }
                    if all(fmt_numeric(rule, v) == s_ for v, s_ in vals.items()):
                        g.numeric = rule
                        return
    special = special_values(n)
    rest = {v: t for v, t in vals.items() if v not in special}
    for pool in (vals, rest if len(rest) >= 16 else None):
        if not pool:
            continue
        for signed in (False, True):
            for scale in (1, 2, 4, 8, 16, 32, 64, 128):
                for style in ("hex", "dec"):
                    for plus in (0, 1, 2):
                        for zero_empty in (False, True):
                            rule = {
                                "width": n,
                                "signed": signed,
                                "scale": scale,
                                "style": style,
                                "plus": plus,
                                "zero_empty": zero_empty,
                            }
                            if all(fmt_numeric(rule, v) == s for v, s in pool.items()):
                                g.numeric = rule
                                if pool is rest:
                                    m.notes.append(
                                        f"group {g.bits}: numeric except special values"
                                    )
                                return
    m.notes.append(
        f"group {g.bits}: no numeric rule fits, e.g. {list(vals.items())[:4]}"
    )
    g.values = {}
    g.rejected = set()
    g.numeric = None
    g.unfit = vals  # type: ignore[attr-defined]


def _assigns(m: Model, n: int, rng) -> list[dict[int, int]]:
    out = []
    for _ in range(n):
        a = {}
        for gi, g in enumerate(m.groups):
            if g.numeric is not None:
                a[gi] = rng.randrange(1 << len(g.bits))
            elif g.values:
                a[gi] = rng.choice(sorted(g.values))
        out.append(a)
    return out


def refine(m: Model, depth: int = 0, rounds: int = 6) -> Model:
    """Split off child forms for field values that change the rendering
    elsewhere (aliases such as IMAD.MOV when a source is RZ)."""
    for _ in range(rounds):
        bad = [b for b in verify(m, 96) if b[1] != "<rejected>"]
        if not bad or depth > 3:
            return m
        votes: dict[tuple[int, int], int] = {}
        trials = []  # (owner, group index, value, word with that group at seed)
        for w, nvt, _pred in bad:
            owner = m.route(w)
            for gi, g in enumerate(owner.groups):
                if g.numeric is not None or not g.values:
                    continue
                v = group_value(w, g.bits)
                sv = group_value(owner.seed, g.bits)
                if v == sv:
                    continue
                w2 = w
                for k, b in enumerate(g.bits):
                    w2 = (w2 & ~(1 << b)) | (((sv >> k) & 1) << b)
                trials.append((owner, gi, v, w2))
        # one nvdisasm batch for every trial, not one run per word
        res = nv.decode(m.arch, [t_[3] for t_ in trials])
        for (owner, gi, v, w2), (k2, t2) in zip(trials, res):
            p2 = owner.predict(w2)
            if k2 == "ok" and p2 is not None and canon(p2) == canon(t2):
                votes[(id(owner), gi, v)] = votes.get((id(owner), gi, v), 0) + 1  # type: ignore[index]
        if not votes:
            if pin_ignored(m, bad):
                continue
            m.notes.append(f"refine: {len(bad)} mismatches with no single-field cause")
            return m
        (oid, gi, v), _n = max(votes.items(), key=lambda kv: kv[1])  # type: ignore[misc]
        owner = _find(m, oid)
        g = owner.groups[gi]
        seed2 = owner.seed
        for k, b in enumerate(g.bits):
            seed2 = (seed2 & ~(1 << b)) | (((v >> k) & 1) << b)
        pins = dict(owner.pinned)  # type: ignore[attr-defined]
        pins.update({b: (v >> k) & 1 for k, b in enumerate(g.bits)})
        try:
            child = child_probe(m.arch, seed2, owner.width, owner.guard_bits, pins)  # type: ignore[attr-defined]
        except ValueError as e:
            m.notes.append(f"refine: child seed refused: {e}")
            return m
        owner.children.append(child)
        g.values.pop(v, None)
        g.rejected.add(v)
        m.notes.append(f"split on bits {g.bits} = {v}: '{child.text}'")
    return m


def pin_ignored(m: Model, bad) -> bool:
    """A bit that changes nothing at the seed can matter once other bits the
    seed holds at zero are set: BAR's bit 9 picks an immediate count from bits
    42-53, which the seed leaves at zero, so neither looks live alone.  Fix at
    its seed value the ignored bit whose reset renders the most failing words
    right (other values are left to the other forms).  True when one was."""
    trials = []
    for w, _nvt, _pred in bad:
        owner = m.route(w)
        for b in owner.ignored:
            if (w >> b) & 1 != (owner.seed >> b) & 1:
                trials.append((owner, b, w ^ (1 << b)))
    if not trials:
        return False
    res = nv.decode(m.arch, [t_[2] for t_ in trials])
    votes: dict = {}
    for (owner, b, w2), (k2, t2) in zip(trials, res):
        p2 = owner.predict(w2)
        if k2 == "ok" and p2 is not None and canon(p2) == canon(t2):
            votes[(id(owner), b)] = votes.get((id(owner), b), 0) + 1
    if not votes:
        return False
    (oid, b), n = max(votes.items(), key=lambda kv: kv[1])
    if n * 4 < len(bad):
        return False
    owner = _find(m, oid)
    owner.ignored = [x for x in owner.ignored if x != b]
    owner.fixed[b] = (owner.seed >> b) & 1
    m.notes.append(f"ignored bit {b} pinned at the seed's value ({n} words)")
    return True


def reset_candidates(owner: Model, w: int) -> list[int]:
    """w with each enumerated group of owner set back to the seed's value."""
    out = []
    for g in owner.groups:
        if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
            continue
        sv = group_value(owner.seed, g.bits)
        w2 = w
        for k, b in enumerate(g.bits):
            w2 = (w2 & ~(1 << b)) | (((sv >> k) & 1) << b)
        out.append(w2)
    return out


def _find(m: Model, oid: int) -> Model:
    if id(m) == oid:
        return m
    for c in m.children:
        r = _find(c, oid)
        if r is not None:
            return r
    return None  # type: ignore[return-value]


def exactness_failures(bad):
    """Over-acceptance (model decodes a word nvdisasm refuses) is tracked
    separately; it does not make a rendering wrong."""
    return [b for b in bad if b[1] != "<rejected>"]


def wrong_renderings(bad):
    """Failures where the model renders a word differently from nvdisasm.
    A word the model declines (prediction None) is left to other forms: the
    emitted constructor does not match it either, so it is not a wrong
    rendering."""
    return [b for b in exactness_failures(bad) if b[2] is not None]


def _parent_of(m: Model, child: Model) -> Model | None:
    for c in m.children:
        if c is child:
            return m
        r = _parent_of(c, child)
        if r is not None:
            return r
    return None


def prune_wrong(m: Model, n: int = 128, rounds: int = 4) -> int:
    """Drop the child forms that render words wrongly, keeping the rest of
    the model; words they took fall back to their parent, which declines
    them (its pinned values are excluded) or renders them, and are checked
    again.  The root itself is never dropped.  Returns the wrong renderings
    left."""
    bad = wrong_renderings(verify(m, n))
    for _ in range(rounds):
        if not bad:
            return 0
        owners = {id(m.route(w)): m.route(w) for w, _, _ in bad}
        cut = 0
        for o in owners.values():
            par = _parent_of(m, o)
            if par is not None:
                par.children = [c for c in par.children if c is not o]
                m.notes.append(f"pruned child form '{o.text}' (wrong renderings)")
                cut += 1
        # wrong words the root renders itself: decline the value of the one
        # enumerated group that, set back to the seed's value, makes the
        # rendering right
        # one nvdisasm run for every candidate below (they are then cached)
        nv.decode(
            m.arch,
            [x for w, _t, _p in bad if m.route(w) is m for x in reset_candidates(m, w)],
        )
        for w, _t, _p in bad:
            if m.route(w) is not m:
                continue
            for g in m.groups:
                if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
                    continue
                v, sv = group_value(w, g.bits), group_value(m.seed, g.bits)
                if v == sv or v not in g.values:
                    continue
                w2 = w
                for k, b in enumerate(g.bits):
                    w2 = (w2 & ~(1 << b)) | (((sv >> k) & 1) << b)
                k2, t2 = nv.decode(m.arch, [w2])[0]
                p2 = m.predict(w2)
                if k2 == "ok" and p2 is not None and canon(p2) == canon(t2):
                    g.values.pop(v)
                    g.rejected.add(v)
                    m.notes.append(
                        f"declined value {v} of group {g.bits} (wrong rendering)"
                    )
                    cut += 1
                    break
        if not cut:
            break
        bad = wrong_renderings(verify(m, n))
    return len(bad)


def _render_marked(owner: Model, w: int, g: Group):
    """Owner's rendering of w with g's segments replaced by markers."""
    a = {gi: group_value(w, gg.bits) for gi, gg in enumerate(owner.groups)}
    gi = owner.groups.index(g)
    saved = (g.values, g.rejected)
    marks = [chr(0xE000 + i) for i in range(len(g.segments))]
    v = a[gi]
    g.values = dict(g.values)
    g.values[v] = marks
    g.rejected = set(g.rejected) - {v}
    try:
        return owner.render(a), marks
    finally:
        g.values, g.rejected = saved


def repair(m: Model, rounds: int = 6) -> int:
    """Fill in group values that were refused at the seed but are valid in
    other contexts, reading their text out of nvdisasm's rendering of the
    failing word.  Returns the remaining number of exactness failures."""
    for _ in range(rounds):
        bad = exactness_failures(verify(m, 128))
        if not bad:
            return 0
        added = 0
        for w, t, pred in bad:
            if pred is not None:
                continue
            owner = m.route(w)
            for g in owner.groups:
                if (
                    g.numeric is not None
                    or getattr(g, "literal", False)
                    or not g.bits
                    or len(g.bits) > ENUM_LIMIT
                ):
                    continue
                v = group_value(w, g.bits)
                if v in g.values:
                    continue
                marked, marks = _render_marked(owner, w, g)
                if marked is None:
                    continue
                pat = re.escape(canon(marked))
                for mk in marks:
                    pat = pat.replace(re.escape(mk), "(.*?)")
                mm = re.fullmatch(pat, canon(t))
                if mm:
                    # recover original spacing-free text; segments never contain spaces in canon form
                    g.values[v] = list(mm.groups())
                    g.rejected.discard(v)
                    added += 1
        if not added:
            return len(bad)
    return len(exactness_failures(verify(m, 128)))


def verify(m: Model, n: int = 64, special: bool = False) -> list[tuple[int, str, str]]:
    """Random joint assignments: model prediction vs nvdisasm.  Returns mismatches.

    With `special`, also each wide enumerated group at its first and last
    value (R0 and RZ), the others random: a zero register is one value in
    256, which random words rarely reach, yet it often prints differently."""
    rng = random.Random(m.seed)
    assigns = []
    for _ in range(n):
        a = {}
        for gi, g in enumerate(m.groups):
            if g.numeric is not None:
                a[gi] = rng.randrange(1 << len(g.bits))
            elif g.values:
                a[gi] = rng.choice(sorted(g.values))
        assigns.append(a)
    if special:
        for gi, g in enumerate(m.groups):
            if g.numeric is not None or len(g.values) < 32:
                continue
            for v in (min(g.values), max(g.values)):
                for _ in range(4):
                    a = dict(rng.choice(assigns))
                    a[gi] = v
                    assigns.append(a)
    words = [m.word_for(a) for a in assigns]
    free = [
        b
        for b in m.ignored
        if not (105 <= b <= 121 and getattr(m, "width", 128) == 128)
    ]
    if free:
        half = len(words) // 2
        for i in range(half, len(words)):
            for b in free:
                if rng.random() < 0.5:
                    words[i] ^= 1 << b
    for c in m.children:  # make sure every child is exercised too
        words += [c.word_for(a) for a in _assigns(c, max(8, n // 4), rng)]
    res = nv.decode(m.arch, words)
    bad = []
    for w, (k, t) in zip(words, res):
        pred = m.predict(w)
        if k == "ok" and reserved(t):
            k = "rej"
        if k != "ok":
            if pred is not None:
                bad.append((w, "<rejected>", pred))
            continue
        if pred is None or canon(pred) != canon(t):
            bad.append((w, strip_guard(t), pred))
    return bad
