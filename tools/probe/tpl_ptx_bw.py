"""P-code templates for Blackwell (sm_100, sm_101, sm_103, sm_120) integer and
compare families, from compiler correspondence.

Evidence class of everything here: COMPILER CORRESPONDENCE, not hardware
verification.  Each PTX instruction was compiled alone by ptxas (CUDA 13.0)
for sm_100/101/103/120 and disassembled; the SASS form it becomes takes its
meaning from the PTX instruction (whose semantics the PTX ISA defines
independently of the architecture).  See ptx_map.json and REPORT.md.

Conventions are those of tools/probe/semantics.py: a template is
f(sel, ops, reg_fields=None) -> str | None, where sel maps a modifier token to
a p-code condition on its group's raw bits ("1:1" when the mnemonic always has
it), ops is [(operand table, kind)], and None keeps the form generic.

Three things the templates need from the emitter, kept here as data so that
nothing in the unified tools changes until someone merges them:

  FAMILY_I         mnemonics whose printed "-R" must export -R (emit.family
                   returns "i" for them).  Without it the negatable source of
                   VIADD / VIADDMNMX is display-only and the template cannot
                   fire on the register forms.
  PROPOSED_SPLIT_BY  additions to semantics.SPLIT_BY: groups whose values the
                   evidence covers only in part (a type group with 8x4 lanes,
                   .RELU on unsigned types, ISETP's 64-bit types).  Splitting
                   them gives one form per value, so the covered values get a
                   body and the rest stay generic.
  operand negation  a negated source's sign bit sits beside its register
                   field (A slot 24..31 -> bit 72, B slot 32..39 -> bit 63, C
                   slot 64..71 -> bit 75).  _neg reads it from the selector so
                   a template can tell which source a "-" belongs to (checked
                   on every IADD3/UIADD3/VIADD/UVIADD/VIADDMNMX/IADD model of
                   the four architectures).
"""

from __future__ import annotations


import semantics as SEM  # noqa: E402

_s, _pset, VALUED, WRITABLE = SEM._s, SEM._pset, SEM.VALUED, SEM.WRITABLE

FAMILY_I = {"VIADD", "UVIADD", "VIADDMNMX"}

# raw register field of a source slot -> the bit that negates it
NEG_BIT = {"pf_24_31": 72, "pf_32_39": 63, "pf_64_71": 75}


def _names_kinds(ops):
    return [n for n, _ in ops], [k for _, k in ops]


def _neg(sel: dict, srcs: list[str], reg_fields: dict | None) -> list[str] | None:
    """The negation condition of each source ("0:1" when it cannot be
    negated); None when a "-" group cannot be tied to one source."""
    rf = reg_fields or {}
    cond = sel.get("-")
    if cond is None:
        return ["0:1"] * len(srcs)
    if cond == "1:1":
        return None
    parts = {p.strip() for p in cond.split(" || ")}
    out, used = [], set()
    for x in srcs:
        bit = NEG_BIT.get(rf.get(x, ""))
        c = f"((pf_{bit}_{bit}:4 == 1))" if bit is not None else None
        if c in parts:
            out.append(c)
            used.add(c)
        else:
            out.append("0:1")
    return out if used == parts else None


def _mod(sel: dict, tok: str, reg_fields: dict | None) -> str:
    """_s for a modifier token that is also a register name (RZ): the
    selector ORs in the register group that prints it, which is not the
    modifier; those disjuncts are dropped."""
    cond = _s(sel, tok)
    if cond in ("0:1", "1:1"):
        return cond
    regs = set((reg_fields or {}).values())
    keep = [
        p
        for p in cond.split(" || ")
        if not any(f"{f}:" in p for f in regs) and "pf_16_23:" not in p
    ]
    return " || ".join(keep) if keep else "0:1"


def _has_ur(sel: dict) -> bool:
    """Some operand of the form is a uniform register (its name group prints
    URn): the register-file offsets below are for R registers only."""
    return any(t.startswith("UR") and t[2:].isdigit() for t in sel)


def _pair(name: str, field: str, tag: str) -> str:
    """Read the register pair Rn+1:Rn named by a raw field (RZ: 0)."""
    return (
        f" local z{tag}:1 = {field}:1 == 255; local o{tag}:4 = zext({field}:1) * 4;"
        f" local {tag}:8 = *[register]:8 o{tag}; {tag} = zext(!z{tag}) * {tag};"
    )


# ---------------------------------------------------------------------------
# IADD3 / UIADD3
# ---------------------------------------------------------------------------


def iadd3_bw(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """IADD3/UIADD3[.X] Rd, Pu, Pv, [-]Ra, [-]Sb, [-]Rc [, Pp, Pq].

    Rule: s = a' + b' + c' (+ Pp + Pq with .X) over 34 bits, where a negated
    source x' = ~x + 1 counts its +1 as a carry; Rd = s mod 2^32; with k
    carries out, Pu = k >= 1, Pv = k >= 2.  The register-file value -x the
    operand exports equals ~x + 1 except when x = 0, where ~0 + 1 = 2^32: that
    one case adds 2^32 to s.

    Blackwell prints both carry-out predicates (PT when unused) on every
    IADD3; the operand roles are those of the GPU-fitted sm_80 IADD3, and
    without a negated source the body is sm_80's (semantics.iadd3).  The
    negated-source rule is sm_80's GPU fit too ("-v counts as ~v+1, the +1 a
    carry"); on Blackwell it is from compiler correspondence,
    sm_100/101/103/120: sub.s64 becomes IADD3 Rlo, P0, PT, Ra, -Rb, RZ then
    IADD3.X Rhi, ..., Ra', ~Rb', RZ, P0, !PT (a - b = a + ~b + 1).

    Not modelled: UIADD3.64 (a 64-bit uniform add; the sm_80 template would
    treat it as 32-bit), .X together with a negated source."""
    if "64" in sel:
        return None
    if "-" not in sel:
        return SEM.iadd3(sel, ops, reg_fields)
    names, kinds = _names_kinds(ops)
    if not ops or kinds[0] not in WRITABLE or kinds[0] == "pred" or sel.get("X"):
        return None
    i, outs = 1, []
    while i < len(ops) and kinds[i] == "pred" and len(outs) < 2:
        outs.append(names[i])
        i += 1
    srcs = names[i : i + 3]
    if len(srcs) != 3 or not all(k in VALUED for k in kinds[i : i + 3]):
        return None
    if len(ops) != i + 3:
        return None
    negs = _neg(sel, srcs, reg_fields)
    if negs is None:
        return None
    rf = reg_fields or {}
    body = ""
    terms = []
    for j, (x, g) in enumerate(zip(srcs, negs)):
        body += f"local n{j}:4 = {x}:4; local w{j}:1 = ({g}) && (n{j} == 0); "
        terms.append(f"zext(n{j}) + (zext(w{j}) << 32)")
    body += "local s:8 = " + " + ".join(terms) + ";"
    body += f" {names[0]} = s:4; local k:8 = s >> 32;"
    for j, (p, cond) in enumerate(zip(outs, ("k >= 1", "k >= 2"))):
        body += _pset(p, cond, rf.get(p), j)
    return body


# ---------------------------------------------------------------------------
# VIADD / UVIADD
# ---------------------------------------------------------------------------

VIADD_TYPES = ("16x2", "32", "S16x2", "S32", "S8x4", "U8x4")


def _lanes16_add(d: str, a: str, b: str) -> str:
    return (
        f"local x:4 = {a}:4; local y:4 = {b}:4; local lo:4 = (x + y) & 0xffff;"
        f" local hi:4 = ((x >> 16) + (y >> 16)) << 16; {d} = hi | lo;"
    )


def viadd(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """VIADD / UVIADD Rd, [-]Ra, [-]Sb (sm_100/103: VIADD[.16x2]; sm_120:
    VIADD.<32|16x2|S32|S16x2|S8x4|U8x4>[.ISAT]).

    Rules, from compiler correspondence, sm_100/101/103/120 (sm_101 has no
    VIADD):
      plain (sm_100/103) / .32 (sm_120)  Rd = a + b mod 2^32, a negated source
          read as -x mod 2^32.  ptxas: add.s32 with an immediate or uniform
          operand -> VIADD R, R, 0x7 / UR (sm_100/103); sub as VIADD R, R, -UR.
          The sm_120 .32 word is the same encoding: the sm_100 VIADD words
          disassemble as VIADD.32 when read as sm_120.
      .16x2 without a negated source  per 16-bit lane, Rd.h = a.h + b.h mod
          2^16.  ptxas: add.u16x2 and add.s16x2 -> VIADD.16x2 (100/103/120).
      .S32.ISAT (sm_120)  Rd = clamp(a' + b', -2^31, 2^31 - 1) in exact
          arithmetic, a negated source being the true -x (so -(-2^31) =
          +2^31).  ptxas: add.sat.s32 -> VIADD.S32.ISAT a, b; sub.sat.s32 ->
          VIADD.S32.ISAT a, -b and -a, b (ptxas does not fold a wrapping
          neg.s32 into it, consistent with an exact negation).
    Left generic: .16x2 with a negated source, S16x2, S8x4, U8x4, ISAT on
    anything but S32, .32 or S32 alone when ISAT is still a variable group, and
    any form whose type or ISAT group is not split (PROPOSED_SPLIT_BY)."""
    names, kinds = _names_kinds(ops)
    if len(ops) != 3 or kinds[0] != "reg" or not all(k in VALUED for k in kinds[1:]):
        return None
    d, a, b = names
    types = [t for t in VIADD_TYPES if t in sel]
    isat = sel.get("ISAT")
    neg = "-" in sel
    if isat is None and set(types) <= {"16x2"}:
        # sm_100/103 layout: a one-bit .16x2 group and nothing else
        lanes = sel.get("16x2", "0:1")
        if lanes == "0:1":
            return f"{d} = {a}:4 + {b}:4;"
        if neg:
            return None
        if lanes == "1:1":
            return _lanes16_add(d, a, b)
        return (
            f"local l:1 = {lanes}; local x:4 = {a}:4; local y:4 = {b}:4;"
            " local lo:4 = (x + y) & 0xffff; local hi:4 = ((x >> 16) + (y >> 16)) << 16;"
            f" {d} = zext(l) * (hi | lo) + zext(!l) * (x + y);"
        )
    fixed = [t for t in types if sel[t] == "1:1"]
    if len(fixed) != 1 or len(types) != 1 or isat not in (None, "1:1", "0:1"):
        return None  # the type or ISAT group is not split
    t, sat = fixed[0], isat == "1:1"
    if t == "32" and not sat:
        return f"{d} = {a}:4 + {b}:4;"
    if t == "16x2" and not sat and not neg:
        return _lanes16_add(d, a, b)
    if t == "S32" and sat:
        negs = _neg(sel, [a, b], reg_fields)
        if negs is None:
            return None
        ga, gb = negs
        return (
            f"local na:4 = {a}:4; local nb:4 = {b}:4;"
            f" local va:8 = sext(na) + (zext(({ga}) && (na == 0x80000000)) << 32);"
            f" local vb:8 = sext(nb) + (zext(({gb}) && (nb == 0x80000000)) << 32);"
            " local s:8 = va + vb; local ov:1 = s s> 0x7fffffff;"
            " local un:1 = s s< 0xffffffff80000000;"
            f" {d} = zext(ov) * 0x7fffffff + zext(un) * 0x80000000 + zext(!ov && !un) * s:4;"
        )
    return None


# ---------------------------------------------------------------------------
# VIMNMX / UVIMNMX, VIMNMX3, VIADDMNMX
# ---------------------------------------------------------------------------

MNMX_TYPES = ("S32", "U32", "S16x2", "U16x2", "S8x4", "U8x4")


def _mnmx_kind(sel: dict) -> tuple[bool, bool, bool] | None:
    """(unsigned, 16-bit lanes, relu) of a form whose type and .RELU groups
    are fixed; None when either still varies or the combination has no
    compiler evidence (8x4 lanes, .RELU on an unsigned type)."""
    present = [t for t in MNMX_TYPES if t in sel]
    if any(sel[t] != "1:1" for t in present) or len(present) > 1:
        return None
    t = present[0] if present else "S32"  # sm_100/103 print S32 as no suffix
    relu = sel.get("RELU")
    if relu not in (None, "1:1"):
        return None
    relu = relu == "1:1"
    if t in ("S8x4", "U8x4") or (relu and t.startswith("U")):
        return None
    return t.startswith("U"), "16x2" in t, relu


def _minmax32(x: str, y: str, u: bool, p: str, out: str, tag: str) -> str:
    lt = f"({x} < {y})" if u else f"({x} s< {y})"
    return (
        f"local lt{tag}:1 = {lt}; local mn{tag}:4 = zext(lt{tag}) * {x} + zext(!lt{tag}) * {y};"
        f" local mx{tag}:4 = zext(lt{tag}) * {y} + zext(!lt{tag}) * {x};"
        f" local {out}:4 = zext({p}) * mn{tag} + zext(!{p}) * mx{tag};"
    )


def vimnmx(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """VIMNMX / UVIMNMX.<S32|U32|S16x2|U16x2>[.RELU] Rd, Ra, Sb, Pp (the sm_120
    layout).

    Rule: Rd = Pp ? min(a, b) : max(a, b), per 16-bit lane for the 16x2
    types, signed for S32/S16x2; .RELU then replaces a negative result (lane)
    by 0.  The roles are those of the GPU-fitted sm_80 IMNMX (Pp = PT for min,
    !PT for max); from compiler correspondence, sm_100/101/103/120: min/max
    .s32/.u32 -> VIMNMX.S32/.U32 a, b, PT/!PT; min/max.relu.s32 ->
    VIMNMX.S32.RELU; min/max.{s,u}16x2 -> VIMNMX.{S,U}16x2;
    min/max.relu.s16x2 -> VIMNMX.S16x2.RELU.  (sm_101 uses IMNMX.)

    Left generic: the sm_100/103 layout VIMNMX Rd, Pu, Pv, Ra, Sb, Pp, whose
    two predicate outputs ptxas always prints as PT, so nothing gives them a
    meaning (the Rd rule is the same: the sm_100 words read as sm_120 print
    the sm_120 VIMNMX form); S8x4/U8x4; .RELU on U32/U16x2; any form whose
    type or .RELU group is not split."""
    names, kinds = _names_kinds(ops)
    if len(ops) != 4 or kinds[0] != "reg" or kinds[3] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:3]):
        return None
    k = _mnmx_kind(sel)
    if k is None:
        return None
    u, lanes, relu = k
    d, a, b, p = names
    body = f"local p:1 = {p} != 0; local x:4 = {a}:4; local y:4 = {b}:4;"
    if not lanes:
        body += " " + _minmax32("x", "y", u, "p", "r", "")
        if relu:
            body += " r = zext(!(r s< 0)) * r;"
        return body + f" {d} = r;"
    for i, part in ((0, ":2"), (1, "(2)")):
        body += (
            f" local a{i}:2 = x{part}; local b{i}:2 = y{part};"
            f" local l{i}:1 = {'(a%d < b%d)' % (i, i) if u else '(a%d s< b%d)' % (i, i)};"
            f" local m{i}:2 = zext(l{i}) * a{i} + zext(!l{i}) * b{i};"
            f" local M{i}:2 = zext(l{i}) * b{i} + zext(!l{i}) * a{i};"
            f" local r{i}:2 = zext(p) * m{i} + zext(!p) * M{i};"
        )
        if relu:
            body += f" r{i} = zext(!(r{i} s< 0)) * r{i};"
    return body + f" {d} = (zext(r1) << 16) | zext(r0);"


def _mnmx3_kind(sel: dict) -> bool | None:
    """unsigned for a 32-bit, non-RELU three-source min/max form."""
    k = _mnmx_kind(sel)
    if k is None or k[1] or k[2]:
        return None
    return k[0]


def vimnmx3(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """VIMNMX3[.U32] Rd, Ra, Sb, Rc, Pp (sm_100/103).

    Rule: Rd = Pp ? min(a, b, c) : max(a, b, c), signed unless .U32.  From
    compiler correspondence, sm_100/103: min.s32 then min.s32 ->
    VIMNMX3 a, b, c, PT; max.u32 then max.u32 -> VIMNMX3.U32 a, b, c, !PT.
    Left generic: the 16x2 types and .RELU (not emitted)."""
    names, kinds = _names_kinds(ops)
    if len(ops) != 5 or kinds[0] != "reg" or kinds[4] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:4]):
        return None
    u = _mnmx3_kind(sel)
    if u is None:
        return None
    d, a, b, c, p = names
    return (
        f"local p:1 = {p} != 0; local x:4 = {a}:4; local y:4 = {b}:4; local z:4 = {c}:4; "
        + _minmax32("x", "y", u, "p", "t", "0")
        + " "
        + _minmax32("t", "z", u, "p", "r", "1")
        + f" {d} = r;"
    )


def viaddmnmx(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """VIADDMNMX[.U32] Rd, Ra, [-]Sb, Rc, Pp (sm_100/103).

    Rule: t = a + b mod 2^32 (a negated b read as -b mod 2^32); Rd = Pp ?
    min(t, c) : max(t, c), signed unless .U32.  From compiler correspondence,
    sm_100/103: add.s32 then min.s32 -> VIADDMNMX a, b, c, PT; sub.s32 then
    min.s32 -> VIADDMNMX a, -b, c, PT; add then max.u32 -> VIADDMNMX.U32
    a, 0x7, c, !PT; add then max.s32 with 0 -> VIADDMNMX a, b, RZ, !PT.
    Needs FAMILY_I so the negatable b exports -b.  Left generic: 16x2 types
    and .RELU (not emitted)."""
    names, kinds = _names_kinds(ops)
    if len(ops) != 5 or kinds[0] != "reg" or kinds[4] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:4]):
        return None
    u = _mnmx3_kind(sel)
    if u is None:
        return None
    d, a, b, c, p = names
    return (
        f"local p:1 = {p} != 0; local x:4 = {a}:4 + {b}:4; local z:4 = {c}:4; "
        + _minmax32("x", "z", u, "p", "r", "")
        + f" {d} = r;"
    )


# ---------------------------------------------------------------------------
# ISETP / UISETP
# ---------------------------------------------------------------------------


def isetp_bw(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """ISETP/UISETP.<cmp>[.U32|.S64|.U64].<bop> Pu, Pv, Ra, Sb, Pp.

    32-bit types: the GPU-fitted sm_80 rule (semantics.isetp), unchanged on
    Blackwell: c = a cmp b (signed unless .U32); Pu = c bop Pp, Pv = !c bop
    Pp.  Compiler correspondence, sm_100/101/103/120: setp.<cmp>.{s32,u32}
    -> ISETP.<cmp'>[.U32].AND P0, PT, a, b, PT with the same operand roles;
    setp.<cmp>.<bop> with a predicate source -> ISETP.<cmp>.<bop> ..., P0.

    .S64/.U64 (sm_120 only): the same with a and b the 64-bit register pairs
    Ra+1:Ra and Sb+1:Sb, or Sb a 32-bit immediate sign-extended to 64 bits
    (also for .U64).  Compiler correspondence, sm_120: setp.<cmp>.{s64,u64}
    -> ISETP.<cmp'>.{S64,U64}.AND; setp.lt.s64 x, -5 and setp.lt.u64 x,
    0xfffffffffffffff0 both print the immediate -0x5 / -0x10, while
    0xfffffff0 and 0x80000000 (not sign-extensions of a 32-bit value) are
    moved into a uniform pair first.

    THE sm_80 TEMPLATE IS WRONG ON sm_120: it fires on the ISETP forms whose
    type group also holds S64/U64 and compares 32 bits.  This one returns None
    there unless the type group is split (PROPOSED_SPLIT_BY).  Left generic:
    .EX, 64-bit types with a uniform-register or constant operand (UISETP
    always), any 64-bit form with an unsplit type group."""
    wide = [t for t in ("S64", "U64") if t in sel]
    if not wide:
        return SEM.isetp(sel, ops, reg_fields)
    if len(wide) != 1 or sel[wide[0]] != "1:1" or "U32" in sel:
        return None
    names, kinds = _names_kinds(ops)
    if len(ops) != 5 or kinds[0] != "pred" or kinds[1] != "pred" or kinds[4] != "pred":
        return None
    if sel.get("EX") or not any(t in sel for t in ("AND", "OR", "XOR")) or _has_ur(sel):
        return None
    rf = reg_fields or {}
    a, b = names[2], names[3]
    fa, fb = rf.get(a), rf.get(b)
    if (
        fa is None
        or kinds[2] not in ("reg", "regsrc")
        or kinds[3] not in ("reg", "regsrc", "num")
    ):
        return None
    body = _pair(a, fa, "A")
    if fb is not None:
        body += _pair(b, fb, "B")
    else:
        body += f" local B:8 = sext({b}:4);"
    S = {
        t: _s(sel, t)
        for t in ("LT", "EQ", "LE", "GT", "NE", "GE", "T", "AND", "OR", "XOR")
    }
    u = "1:1" if wide[0] == "U64" else "0:1"
    return (
        body
        + f" local u:1 = {u}; local lt:1 = (u && (A < B)) || (!u && (A s< B)); local eq:1 = A == B;"
        f" local c:1 = ({S['LT']} && lt) || ({S['EQ']} && eq) || ({S['LE']} && (lt || eq))"
        f" || ({S['GT']} && !(lt || eq)) || ({S['NE']} && !eq) || ({S['GE']} && !lt) || {S['T']};"
        f" local p:1 = {names[4]} != 0; local n:1 = !c;"
        + _pset(
            names[1],
            f"({S['AND']} && (n && p)) || ({S['OR']} && (n || p)) || ({S['XOR']} && (n ^^ p))",
            rf.get(names[1]),
            1,
        )
        + _pset(
            names[0],
            f"({S['AND']} && (c && p)) || ({S['OR']} && (c || p)) || ({S['XOR']} && (c ^^ p))",
            rf.get(names[0]),
            0,
        )
    )


# ---------------------------------------------------------------------------
# IADD.64 (sm_120)
# ---------------------------------------------------------------------------


def iadd64(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """IADD.64 Rd, [-]Ra, [-]Sb (sm_120, no predicate output).

    Rule: Rd+1:Rd = a' + b' mod 2^64, where a and b are the register pairs
    Ra+1:Ra / Sb+1:Sb (or Sb a 32-bit immediate sign-extended to 64 bits) and
    a negated source is the 64-bit two's complement negation.  From compiler
    correspondence, sm_120: add.{s64,u64} -> IADD.64 R2, R2, R4 / 0x4d / UR6;
    sub.s64 -> IADD.64 R2, R2, -R4 / -UR6, and R2, -R2, R4 for b - a;
    add.s64 x, -77 and sub.s64 x, 77 -> IADD.64 R2, R2, -0x4d.

    Left generic: the 32-bit IADD (not emitted), the forms with a predicate
    output (not emitted), a uniform-register Sb (the pair layout of UR in the
    register space is not checked here), an unsplit .64 group."""
    if sel.get("64") != "1:1":
        return None
    names, kinds = _names_kinds(ops)
    if len(ops) != 3 or kinds[0] != "reg" or not all(k in VALUED for k in kinds[1:]):
        return None
    if _has_ur(sel) or sel.get("X"):
        return None
    rf = reg_fields or {}
    d, a, b = names
    fd, fa, fb = rf.get(d), rf.get(a), rf.get(b)
    if fd is None or fa is None:
        return None
    negs = _neg(sel, [a, b], reg_fields)
    if negs is None:
        return None
    ga, gb = negs
    body = _pair(a, fa, "A") + f" A = zext(!({ga})) * A + zext({ga}) * (0 - A);"
    if fb is not None:
        body += _pair(b, fb, "B") + f" B = zext(!({gb})) * B + zext({gb}) * (0 - B);"
    else:
        body += f" local B:8 = sext({b}:4);"
    return (
        body + f" local r:8 = A + B; local dz:1 = {fd}:1 == 255; if (dz) goto <done64>;"
        f" local wro:4 = zext({fd}:1) * 4; *[register]:8 wro = r; <done64>"
    )


# ---------------------------------------------------------------------------
# I2FP, SEL
# ---------------------------------------------------------------------------


def i2fp(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """I2FP.F32.<S32|U32>[.RZ] Rd, Sb.

    Rule: Rd = the 32-bit integer b (signed for S32) converted to binary32,
    rounded to nearest even, or toward zero with .RZ.  From compiler
    correspondence, sm_100/101/103/120: cvt.rn.f32.{s32,u32} ->
    I2FP.F32.{S32,U32}; cvt.rz.f32.{s32,u32} -> I2FP.F32.{S32,U32}.RZ
    (cvt.rm/.rp use I2F).  .RZ is modelled by clearing the bits below the
    24 most significant ones of |b|, which makes the conversion exact.
    Left generic: I2FP.F16x2.{S4x2,U4x2} and any form whose type group still
    holds a 4x2 value."""
    if any(t in sel for t in ("F16x2", "S4x2", "U4x2", "B1", "B2", "B3")):
        return None
    if "S32" not in sel and "U32" not in sel:
        return None
    names, kinds = _names_kinds(ops)
    if len(ops) != 2 or kinds[0] != "reg" or kinds[1] not in VALUED:
        return None
    d, b = names
    return (
        f"local x:4 = {b}:4; local u:1 = {_s(sel, 'U32')}; local ng:1 = !u && (x s< 0);"
        " local m:8 = zext(!ng) * zext(x) + zext(ng) * zext(0 - x);"
        " local lz:8 = lzcount(m); local dr:8 = zext(lz < 40) * (40 - lz);"
        " local mt:8 = (m >> dr) << dr;"
        f" local rz:1 = {_mod(sel, 'RZ', reg_fields)}; local mm:8 = zext(rz) * mt + zext(!rz) * m;"
        " local sv:8 = zext(!ng) * mm + zext(ng) * (0 - mm);"
        f" {d} = int2float(sv);"
    )


def sel_(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """SEL / USEL Rd, Ra, Sb, Pp: Rd = Pp ? a : b.

    From compiler correspondence, sm_100/101/103/120: selp.b32 d, a, 77, p ->
    SEL R, Ra, 0x4d, P0 after the ISETP computing p; setp then selp of
    constants -> SEL R, RZ, 0x1, !P0.  Left generic: SEL.64 / USEL.64 (sm_120)
    and any form whose .64 group is not split."""
    if "64" in sel:
        return None
    names, kinds = _names_kinds(ops)
    if len(ops) != 4 or kinds[0] != "reg" or kinds[3] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:3]):
        return None
    d, a, b, p = names
    return f"local p:1 = {p} != 0; {d} = zext(p) * {a}:4 + zext(!p) * {b}:4;"


# ---------------------------------------------------------------------------
# FSETP: a candidate only (see CANDIDATES)
# ---------------------------------------------------------------------------


def fsetp(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """FSETP.<cmp>[.FTZ].<bop> Pu, Pv, Ra, Sb, Pp.

    Rule: c = a cmp b over binary32 (ordered cmp false on NaN, the U forms
    true on NaN, NUM = both ordered, NAN = either NaN; .FTZ reads a denormal
    source as 0); Pu = c bop Pp; Pv = !c bop Pp.  The comparison is from
    compiler correspondence, sm_100/101/103/120 (setp.lt.f32 -> FSETP.GEU
    with the result inverted by its user, setp.ne -> FSETP.NE, setp.num ->
    FSETP.NAN inverted, setp.lt.ftz -> FSETP.GEU.FTZ, |a| and -a fold into
    the source operand).  The Pv rule is NOT: ptxas never gives FSETP a
    second destination other than PT, so Pv = !c bop Pp is carried over from
    the GPU-fitted ISETP by analogy.  Hence a candidate, not proposed."""
    names, kinds = _names_kinds(ops)
    if len(ops) != 5 or kinds[0] != "pred" or kinds[1] != "pred" or kinds[4] != "pred":
        return None
    if not any(t in sel for t in ("AND", "OR", "XOR")) or not all(
        k in VALUED for k in kinds[2:4]
    ):
        return None
    rf = reg_fields or {}
    C = (
        "F",
        "LT",
        "EQ",
        "LE",
        "GT",
        "NE",
        "GE",
        "NUM",
        "NAN",
        "LTU",
        "EQU",
        "LEU",
        "GTU",
        "NEU",
        "GEU",
        "T",
    )
    S = {t: _s(sel, t) for t in C + ("AND", "OR", "XOR", "FTZ")}
    a, b = names[2], names[3]
    return (
        f"local x:4 = {a}:4; local y:4 = {b}:4; local fz:1 = {S['FTZ']};"
        " x = zext(!(fz && ((x & 0x7f800000) == 0))) * x;"
        " y = zext(!(fz && ((y & 0x7f800000) == 0))) * y;"
        " local un:1 = nan(x) || nan(y); local lt:1 = x f< y; local eq:1 = x f== y;"
        " local gt:1 = y f< x;"
        f" local c:1 = ({S['LT']} && !un && lt) || ({S['EQ']} && !un && eq)"
        f" || ({S['LE']} && !un && (lt || eq)) || ({S['GT']} && !un && gt)"
        f" || ({S['NE']} && !un && !eq) || ({S['GE']} && !un && (gt || eq))"
        f" || ({S['NUM']} && !un) || ({S['NAN']} && un)"
        f" || ({S['LTU']} && (un || lt)) || ({S['EQU']} && (un || eq))"
        f" || ({S['LEU']} && (un || lt || eq)) || ({S['GTU']} && (un || gt))"
        f" || ({S['NEU']} && (un || !eq)) || ({S['GEU']} && (un || gt || eq)) || {S['T']};"
        f" local p:1 = {names[4]} != 0; local n:1 = !c;"
        + _pset(
            names[1],
            f"({S['AND']} && (n && p)) || ({S['OR']} && (n || p)) || ({S['XOR']} && (n ^^ p))",
            rf.get(names[1]),
            1,
        )
        + _pset(
            names[0],
            f"({S['AND']} && (c && p)) || ({S['OR']} && (c || p)) || ({S['XOR']} && (c ^^ p))",
            rf.get(names[0]),
            0,
        )
    )


# ---------------------------------------------------------------------------

PROPOSED = {
    "IADD3": iadd3_bw,
    "UIADD3": iadd3_bw,
    "VIADD": viadd,
    "UVIADD": viadd,
    "VIMNMX": vimnmx,
    "UVIMNMX": vimnmx,
    "VIMNMX3": vimnmx3,
    "VIADDMNMX": viaddmnmx,
    "ISETP": isetp_bw,
    "UISETP": isetp_bw,
    "IADD": iadd64,
    "I2FP": i2fp,
    "SEL": sel_,
    "USEL": sel_,
}

# a body whose comparison is evidenced but whose second predicate output is
# carried over from ISETP by analogy: not proposed
CANDIDATES = {"FSETP": fsetp}

PROPOSED_SPLIT_BY = {
    "VIADD": {"16x2", "ISAT"},
    "UVIADD": {"16x2", "ISAT"},
    "VIMNMX": {"S32", "U32", "RELU"},
    "UVIMNMX": {"S32", "U32", "RELU"},
    "VIMNMX3": {"U32", "RELU"},
    "VIADDMNMX": {"U32", "RELU"},
    "ISETP": {"S64"},
    "UISETP": {"S64"},
    "IADD": {"64"},
    "SEL": {"64"},
    "USEL": {"64"},
}
