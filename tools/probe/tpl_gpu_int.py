"""P-code templates for NVIDIA SASS integer instructions, fitted on the A100
(sm_80) by running every word on the GPU and keeping only rules that match
every observation.

Same signature and conventions as tools/probe/semantics.py:
f(sel, ops, reg_fields=None) -> str | None, where sel maps a modifier token to
its p-code condition, ops is [(operand table, kind)], and reg_fields maps an
operand table to its raw register field.  A template returns None for any
form it cannot model exactly; the emitter then keeps the generic body.
"""

from __future__ import annotations

import re

from semantics import VALUED, WRITABLE, _pset, _s  # noqa: E402,F401
import semantics as _SEM  # noqa: E402

# tokens that name operands or operand decorations, not modifiers
_OPERANDISH = re.compile(r"^(U?R\d+|U?RZ|!?U?P\d|!?U?PT|reuse|[-~!|]|SR_\w*)$")


def _mods(sel: dict) -> set[str]:
    return {t for t in sel if not _OPERANDISH.match(t)}


def _only(sel: dict, allowed: set[str]) -> bool:
    """Every modifier the form can print is one the template models."""
    return _mods(sel) <= allowed


def _shape(ops, *kinds) -> bool:
    """ops has exactly these kinds; 'v' is any valued source."""
    if len(ops) != len(kinds):
        return False
    for (_, k), want in zip(ops, kinds):
        if want == "v":
            if k not in SRC:
                return False
        elif want == "d":
            if k not in WRITABLE or k == "pred":
                return False
        elif k != want:
            return False
    return True


# source kinds whose exported value is the operand's value: a literal ("lit")
# may be RZ, which exports the RZ register (not held at 0), and a template
# cannot tell it from a literal immediate
SRC = ("regsrc", "num", "cbuf")


def _clamp32(x: str) -> str:
    return f"(zext({x} < 32) * {x} + zext({x} >= 32) * 32)"


# ---- single-source bit operations ------------------------------------------


def iabs(sel, ops, reg_fields=None):
    """IABS Rd, Sb, fitted on the A100 (sm_80): Rd = |Sb| as a signed 32-bit
    value (|0x80000000| = 0x80000000)."""
    if not _shape(ops, "d", "v") or not _only(sel, set()):
        return None
    d, b = ops[0][0], ops[1][0]
    return f"local b:4 = {b}:4; {d} = zext(b s< 0) * (0 - b) + zext(b s>= 0) * b;"


def popc(sel, ops, reg_fields=None):
    """POPC Rd, [~]Sb, fitted on the A100 (sm_80): Rd = number of 1 bits of Sb
    (of ~Sb when inverted; the operand exports the inverted value)."""
    if not _shape(ops, "d", "v") or not _only(sel, set()):
        return None
    d, b = ops[0][0], ops[1][0]
    return f"local b:4 = {b}:4; {d} = popcount(b);"


def brev(sel, ops, reg_fields=None):
    """BREV Rd, Sb, fitted on the A100 (sm_80): Rd = Sb with its 32 bits in
    reverse order."""
    if not _shape(ops, "d", "v") or not _only(sel, set()):
        return None
    d, b = ops[0][0], ops[1][0]
    return (
        f"local x:4 = {b}:4;"
        " x = ((x >> 1) & 0x55555555) | ((x & 0x55555555) << 1);"
        " x = ((x >> 2) & 0x33333333) | ((x & 0x33333333) << 2);"
        " x = ((x >> 4) & 0x0f0f0f0f) | ((x & 0x0f0f0f0f) << 4);"
        " x = ((x >> 8) & 0x00ff00ff) | ((x & 0x00ff00ff) << 8);"
        f" {d} = (x >> 16) | (x << 16);"
    )


def flo(sel, ops, reg_fields=None):
    """FLO[.U32][.SH] Rd, [~]Sb, fitted on the A100 (sm_80): b = Sb, or ~Sb
    when signed (no .U32) and negative; Rd = bit index of b's highest 1
    (31 - lzcount), with .SH the count of zeros above it (lzcount); b = 0
    gives 0xffffffff either way."""
    if not _shape(ops, "d", "v") or not _only(sel, {"U32", "SH"}):
        return None
    d, b = ops[0][0], ops[1][0]
    return (
        f"local b:4 = {b}:4; local u:1 = {_s(sel, 'U32')}; local sh:1 = {_s(sel, 'SH')};"
        " local ng:1 = !u && (b s< 0); b = zext(ng) * ~b + zext(!ng) * b;"
        " local z:4 = lzcount(b); local r:4 = zext(sh) * z + zext(!sh) * (31 - z);"
        f" {d} = zext(b == 0) * 0xffffffff + zext(b != 0) * r;"
    )


# ---- two-source bit-field operations ----------------------------------------


def bmsk(sel, ops, reg_fields=None):
    """BMSK[.W] Rd, Ra, Sb, fitted on the A100 (sm_80): Rd = ((1 << w) - 1)
    << p, p = Ra and w = Sb, each masked to 5 bits with .W and clamped at 32
    without; bits shifted past bit 31 are lost."""
    if not _shape(ops, "d", "v", "v") or not _only(sel, {"W"}):
        return None
    d, a, b = (n for n, _ in ops)
    return (
        f"local p:4 = {a}:4; local w:4 = {b}:4; local wr:1 = {_s(sel, 'W')};"
        f" p = zext(wr) * (p & 31) + zext(!wr) * {_clamp32('p')};"
        f" w = zext(wr) * (w & 31) + zext(!wr) * {_clamp32('w')};"
        " local one:8 = 1; local m:8 = ((one << zext(w)) - 1) << zext(p);"
        f" {d} = m:4;"
    )


def sgxt(sel, ops, reg_fields=None):
    """SGXT[.W][.U32] Rd, Ra, Sb, fitted on the A100 (sm_80): w = Sb masked
    to 5 bits (.W) or clamped at 32; Rd = the low w bits of Ra, sign-extended
    from bit w-1 (zero-extended with .U32); w = 0 gives 0."""
    if not _shape(ops, "d", "v", "v") or not _only(sel, {"W", "U32"}):
        return None
    d, a, b = (n for n, _ in ops)
    return (
        f"local a:4 = {a}:4; local w:4 = {b}:4; local wr:1 = {_s(sel, 'W')}; local u:1 = {_s(sel, 'U32')};"
        f" w = zext(wr) * (w & 31) + zext(!wr) * {_clamp32('w')};"
        " local k:4 = 32 - w; local up:4 = a << k;"
        " local r:4 = zext(u) * (up >> k) + zext(!u) * (up s>> k);"
        f" {d} = zext(w != 0) * r;"
    )


def sel_(sel, ops, reg_fields=None):
    """SEL Rd, Ra, Sb, [!]Pp, fitted on the A100 (sm_80): Rd = Pp ? Ra : Sb
    (the operand exports !Pp when negated)."""
    if not _shape(ops, "d", "v", "v", "pred") or not _only(sel, set()):
        return None
    d, a, b, p = (n for n, _ in ops)
    return f"local c:1 = {p} != 0; {d} = zext(c) * {a}:4 + zext(!c) * {b}:4;"


# ---- byte permute -------------------------------------------------------------

# result byte i takes byte T[mode][s][i] of Rc:Ra, s = the selector's low 2 bits
PRMT_MODES = {
    "F4E": [[0, 1, 2, 3], [1, 2, 3, 4], [2, 3, 4, 5], [3, 4, 5, 6]],
    "B4E": [[0, 7, 6, 5], [1, 0, 7, 6], [2, 1, 0, 7], [3, 2, 1, 0]],
    "RC8": [[0, 0, 0, 0], [1, 1, 1, 1], [2, 2, 2, 2], [3, 3, 3, 3]],
    "ECL": [[0, 1, 2, 3], [1, 1, 2, 3], [2, 2, 2, 3], [3, 3, 3, 3]],
    "ECR": [[0, 0, 0, 0], [0, 1, 1, 1], [0, 1, 2, 2], [0, 1, 2, 3]],
    "RC16": [[0, 1, 0, 1], [2, 3, 2, 3], [0, 1, 0, 1], [2, 3, 2, 3]],
}


def _packed(table) -> int:
    """The table as 3-bit byte indices, entry (s, i) at bit 12 * s + 3 * i."""
    return sum(
        n << (12 * s + 3 * i) for s, row in enumerate(table) for i, n in enumerate(row)
    )


def prmt(sel, ops, reg_fields=None):
    """PRMT[.F4E|.B4E|.RC8|.ECL|.ECR|.RC16] Rd, Ra, Sb, Rc, fitted on the A100
    (sm_80): v = Rc:Ra (Ra bytes 0-3, Rc bytes 4-7), Sb the selector.  No
    mode: result byte i is byte n & 7 of v, n = Sb's nibble i, replaced by
    its sign (0xff or 0) when n & 8.  A mode: result byte i is byte
    T[s][i] of v, s = Sb & 3, from the mode's table (PRMT_MODES)."""
    if not _shape(ops, "d", "v", "v", "v") or not _only(sel, set(PRMT_MODES)):
        return None
    d, a, b, c = (n for n, _ in ops)
    modes = [m for m in PRMT_MODES if m in sel]
    body = (
        f"local v:8 = (zext({c}:4) << 32) | zext({a}:4); local s:4 = {b}:4;"
        " local q:8 = zext(s & 3) * 12;"
        " local md:1 = "
        + (" || ".join(f"({_s(sel, m)})" for m in modes) or "0:1")
        + ";"
        + "".join(f" local k{m}:8 = {_packed(PRMT_MODES[m]):#x};" for m in modes)
    )
    parts = []
    for i in range(4):
        tbl = (
            " + ".join(
                f"zext({_s(sel, m)}) * ((k{m} >> (q + {3 * i})) & 7)" for m in modes
            )
            or "0"
        )
        body += (
            f" local t{i}:8 = {tbl};"
            f" local n{i}:4 = zext(!md) * ((s >> {4 * i}) & 7) + t{i}:4;"
            f" local g{i}:1 = !md && (((s >> {4 * i + 3}) & 1) == 1);"
            f" local y{i}:8 = (v >> zext(n{i} * 8)) & 0xff;"
            f" y{i} = zext(g{i}) * ((0 - (y{i} >> 7)) & 0xff) + zext(!g{i}) * y{i};"
        )
        parts.append(f"(y{i} << {8 * i})")
    return body + f" local r:8 = {' | '.join(parts)}; {d} = r:4;"


# ---- chained compare ------------------------------------------------------------


def isetp(sel, ops, reg_fields=None):
    """ISETP.<cmp>[.U32].<bop>[.EX] Pu, Pv, Ra, Sb, Pp [, Pq], fitted on the A100
    (sm_80).  Without .EX: the existing rule (semantics.isetp).  With .EX
    (the high word of a chained 64-bit compare, Pq the low words' result):
    lt, eq, gt compare Ra with Sb (signed unless .U32); c = lt || (eq && Pq)
    for LT and LE, gt || (eq && Pq) for GT and GE, eq && Pq for EQ,
    !eq || Pq for NE, 0 for F, 1 for T.  Pu = c <bop> Pp, Pv = !c <bop> Pp;
    when Pu and Pv are one predicate, Pu wins."""
    if not sel.get("EX"):
        return _SEM.isetp(sel, ops, reg_fields)
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if (
        len(ops) != 6
        or kinds[0] != "pred"
        or kinds[1] != "pred"
        or kinds[4] != "pred"
        or kinds[5] != "pred"
    ):
        return None
    if not all(k in SRC for k in kinds[2:4]):
        return None
    if not _only(
        sel,
        {"F", "LT", "EQ", "LE", "GT", "NE", "GE", "T", "U32", "AND", "OR", "XOR", "EX"},
    ):
        return None
    if not any(t in sel for t in ("AND", "OR", "XOR")):
        return None
    rf = reg_fields or {}
    S = {
        t: _s(sel, t)
        for t in ("LT", "EQ", "LE", "GT", "NE", "GE", "T", "U32", "AND", "OR", "XOR")
    }
    return (
        f"local a:4 = {names[2]}:4; local b:4 = {names[3]}:4; local u:1 = {S['U32']};"
        " local lt:1 = (u && (a < b)) || (!u && (a s< b)); local eq:1 = a == b; local gt:1 = !lt && !eq;"
        f" local q:1 = {names[5]} != 0; local tie:1 = eq && q;"
        f" local c:1 = (({S['LT']}) && (lt || tie)) || (({S['LE']}) && (lt || tie))"
        f" || (({S['GT']}) && (gt || tie)) || (({S['GE']}) && (gt || tie))"
        f" || (({S['EQ']}) && tie) || (({S['NE']}) && (!eq || q)) || ({S['T']});"
        f" local p:1 = {names[4]} != 0; local n:1 = !c;"
        + _pset(
            names[1],
            f"(({S['AND']}) && (n && p)) || (({S['OR']}) && (n || p)) || (({S['XOR']}) && (n ^^ p))",
            rf.get(names[1]),
            1,
        )
        + _pset(
            names[0],
            f"(({S['AND']}) && (c && p)) || (({S['OR']}) && (c || p)) || (({S['XOR']}) && (c ^^ p))",
            rf.get(names[0]),
            0,
        )
    )


# ---- carry chains ---------------------------------------------------------------

# The Volta-and-later layout (sm_80 checked with nvdisasm): the negation
# bit of each source operand, keyed by the source's position, and the
# register field a register source has in that layout.
NEG_BIT = {0: "pf_72_72", 1: "pf_63_63", 2: "pf_75_75"}
SRC_FIELD = {
    0: {"pf_24_31"},
    1: {"pf_32_39", "pf_32_37"},
    2: {"pf_64_71"},
}  # pf_32_37: a uniform register
CARRY_FIELD = ("pf_81_83", "pf_84_86")  # the carry-out predicates Pu, Pv


def _forced_ones(term: str) -> set[int] | None:
    """The bits a selector term ((pf_a_b:4 == v) && ...) requires to be 1;
    None when the term has another shape."""
    ones = set()
    for c in term.strip().strip("()").split(" && "):
        m = re.fullmatch(r"\(?(pf_(\d+)_(\d+)):4 == (\d+)\)?", c.strip())
        if not m:
            return None
        lo, hi, v = int(m.group(2)), int(m.group(3)), int(m.group(4))
        ones |= {lo + k for k in range(hi - lo + 1) if (v >> k) & 1}
    return ones


def _negations(
    sel: dict, srcs: list[tuple[str, str]], reg_fields: dict, tok: str = "-"
) -> dict | None:
    """Which sources a "-" negates: {source position: condition}.  Each term
    of the "-" selector must force exactly one of the negation bits (NEG_BIT).
    None when a term has another shape or a register source sits in another
    field than this layout's (the bit-to-operand mapping would be a guess)."""
    for i, (n, k) in enumerate(srcs):
        f = reg_fields.get(n)
        if k == "regsrc" and f is not None and f not in SRC_FIELD[i]:
            return None
    cond = sel.get(tok)
    if cond is None:
        return {}
    out: dict = {}
    bit_of = {int(f.split("_")[1]): i for i, f in NEG_BIT.items()}
    for term in cond.split(" || "):
        ones = _forced_ones(term)
        if ones is None:
            return None
        hit = ones & set(bit_of)
        if len(hit) != 1:
            return None
        pos = bit_of[hit.pop()]
        if pos >= len(srcs):
            return None
        out.setdefault(pos, []).append(term.strip())
    return {p: " || ".join(ts) for p, ts in out.items()}


def iadd3(sel, ops, reg_fields=None):
    """IADD3[.X] Rd, [Pu, [Pv,]] Ra, Sb, Rc [, Pp, Pq], fitted on the A100
    (sm_80): s = Ra + Sb + Rc (+ Pp + Pq with .X) as an unbounded sum where a
    negated source -v counts as ~v + 1 (so -0 adds 2^32: a carry) and an
    inverted one ~v as ~v; Rd = s mod 2^32; with k = s >> 32 carries out,
    Pu (bits 81-83) = k >= 1 and Pv (bits 84-86) = k >= 2, Pu winning when
    both are one predicate.  nvdisasm prints no PT carry-out, so a single
    printed one is placed by its field."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if not ops or kinds[0] != "reg":
        return None
    if not _only(sel, {"X"}):
        return None
    i = 1
    outs = []
    while i < len(ops) and kinds[i] == "pred" and len(outs) < 2:
        outs.append(names[i])
        i += 1
    srcs = names[i : i + 3]
    if len(srcs) != 3 or not all(k in SRC for k in kinds[i : i + 3]):
        return None
    ins = names[i + 3 :]
    if any(k != "pred" for k in kinds[i + 3 :]) or len(ins) not in (0, 2):
        return None
    if ins and not sel.get("X"):
        return None
    rf = reg_fields or {}
    neg = _negations(sel, list(zip(srcs, kinds[i : i + 3])), rf)
    if neg is None:
        return None
    body = "local s:8 = " + " + ".join(f"zext({x}:4)" for x in srcs)
    if ins:
        x = _s(sel, "X")
        body += "".join(f" + zext(({x}) && ({p} != 0))" for p in ins)
    body += ";"
    for j, cond in sorted(neg.items()):
        # -0 is ~0 + 1 = 2^32: the operand exports 0, the +1 is a carry
        body += f" local z{j}:8 = zext(({cond}) && ({srcs[j]}:4 == 0)); s = s + (z{j} << 32);"
    # a printed carry-out is Pu (bits 81-83, k >= 1) or Pv (bits 84-86,
    # k >= 2) by its field: nvdisasm leaves a PT carry-out out, so a lone
    # predicate may be either.  Pv first: when they are one predicate, Pu wins.
    conds = {CARRY_FIELD[0]: "k >= 1", CARRY_FIELD[1]: "k >= 2"}
    fs = [rf.get(p) for p in outs]
    if any(f not in conds for f in fs) or len(set(fs)) != len(fs):
        return None
    body += f" {names[0]} = s:4; local k:8 = s >> 32;"
    for j, (p, f) in sorted(
        enumerate(zip(outs, fs)), key=lambda x: x[1][1] != CARRY_FIELD[1]
    ):
        body += _pset(p, conds[f], f, j)
    return body


# ---- multiply-add -----------------------------------------------------------------


def imad(sel, ops, reg_fields=None):
    """IMAD[.MOV|.SHL|.IADD][.U32][.X] Rd, Ra, Sb, [-|~]Rc [, [!]Pp], fitted on
    the A100 (sm_80): Rd = low word of Ra * Sb + Rc (+ Pp with .X), the
    operand exporting -Rc or ~Rc; the aliases (.MOV, .SHL, .IADD) and .U32
    change only the rendering.  .HI and .WIDE: see imad_wide.  An operand
    the probe fixed as a literal (RZ or an immediate) leaves the form
    generic: a literal RZ exports the RZ register, not 0."""
    if sel.get("HI") or sel.get("WIDE"):
        return imad_wide(sel, ops, reg_fields)
    if not _only(sel, {"U32", "MOV", "SHL", "IADD", "X"}):
        return None
    if sel.get("X"):
        if sel.get("X") != "1:1" or not _shape(ops, "d", "v", "v", "v", "pred"):
            return None
    elif not _shape(ops, "d", "v", "v", "v"):
        return None
    d, a, b, c = (n for n, _ in ops[:4])
    body = f"{d} = {a}:4 * {b}:4 + {c}:4"
    if sel.get("X"):
        body += f" + zext({ops[4][0]} != 0)"
    return body + ";"


def _rc_mod(sel: dict, tok: str) -> str | None:
    """The condition of a "-" or "~" on Rc (bit 75): "0:1" when the form has
    none, None when the selector tests anything but bit 75."""
    cond = sel.get(tok)
    if cond is None:
        return "0:1"
    for term in cond.split(" || "):
        ones = _forced_ones(term)
        if ones is None or not (ones & {75}) or ones & {72, 63}:
            return None
    return cond


def imad_wide(sel, ops, reg_fields=None):
    """IMAD.HI / IMAD.WIDE [.U32][.X] Rd, Ra, Sb, [~]Rc [, [!]Pp], fitted on the
    A100 (sm_80): r = Ra * Sb + c (+ Pp with .X), Ra and Sb signed unless
    .U32, c the register pair Rc+1:Rc (RZ: 0), all 64 bits negated with -
    or inverted with ~; .HI writes the high word of r to Rd, .WIDE all of r
    to Rd+1:Rd.  (semantics.imad_hi ignores a "-" on Rc.)"""
    hi, wide = sel.get("HI") == "1:1", sel.get("WIDE") == "1:1"
    if not (hi or wide) or not _only(sel, {"HI", "WIDE", "U32", "X"}):
        return None
    x = bool(sel.get("X"))
    if x and (sel.get("X") != "1:1" or not _shape(ops, "d", "v", "v", "v", "pred")):
        return None
    if not x and not _shape(ops, "d", "v", "v", "v"):
        return None
    inv, neg = _rc_mod(sel, "~"), _rc_mod(sel, "-")
    if inv is None or neg is None or (neg != "0:1" and NEG_RC is None):
        return None
    rf = reg_fields or {}
    names = [n for n, _ in ops]
    fc, fd = rf.get(names[3]), rf.get(names[0])
    if fc not in SRC_FIELD[2] or (wide and fd is None):
        return None  # c is read through the register file by its field
    u = _s(sel, "U32")
    body = (
        f"local u:1 = {u}; local a:8 = zext(u) * zext({names[1]}:4) + zext(!u) * sext({names[1]}:4);"
        f" local b:8 = zext(u) * zext({names[2]}:4) + zext(!u) * sext({names[2]}:4);"
        f" local ro:4 = zext({fc}:1) * 4; local z:1 = {fc}:1 == 255; local c:8 = *[register]:8 ro;"
        f" c = zext(!z) * c; local iv:1 = {inv}; c = zext(iv) * ~c + zext(!iv) * c;"
    )
    if neg != "0:1":
        body += f" local ng:1 = {neg}; " + NEG_RC
    body += " local r:8 = a * b + c"
    if x:
        body += f" + zext({names[4]} != 0)"
    body += ";"
    if hi:
        return body + f" {names[0]} = r(4);"
    # an RZ destination writes nothing (the pair would run past RZ)
    return (
        body + f" local dz:1 = {fd}:1 == 255; if (dz) goto <done>;"
        f" local wro:4 = zext({fd}:1) * 4; *[register]:8 wro = r; <done>"
    )


# a "-" on Rc in IMAD.HI / IMAD.WIDE negates the whole 64-bit pair (fit_imad,
# "pair"); the body reads the pair through the register file, unnegated
NEG_RC = "c = zext(ng) * (0 - c) + zext(!ng) * c;"


# ---- shift and add ------------------------------------------------------------------


def lea(sel, ops, reg_fields=None):
    """LEA[.HI[.SX32]][.X] Rd, [Pu,] Ra, Sb, [Rc,] s [, [!]Pp], fitted on the
    A100 (sm_80): t = Ra << s (32 bits); .HI: t = high word of Rc:Ra << s,
    with Rc = Ra's sign (0 or 0xffffffff) for .SX32.  A "-" or "~" on Ra
    applies to t (not to Ra before the shift): t = -t or ~t; on Sb, to Sb.
    sum = t + Sb (+ Pp with .X) with each negated value -x counted as
    ~x + 1, the +1 a carry; Rd = sum mod 2^32, Pu = sum >= 2^32.  A .HI
    form whose Rc is an immediate is not modelled (it differs on the GPU)."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if not _only(sel, {"HI", "SX32", "X"}) or any(
        sel.get(t, "1:1") != "1:1" for t in ("HI", "SX32", "X")
    ):
        return None
    hi, sx, x = bool(sel.get("HI")), bool(sel.get("SX32")), bool(sel.get("X"))
    if sx and not hi:
        return None
    if not ops or kinds[0] != "reg":
        return None
    rf = reg_fields or {}
    i = 1
    pu = None
    if i < len(ops) and kinds[i] == "pred":
        pu = names[i]
        if rf.get(pu) != CARRY_FIELD[0]:
            return None
        i += 1
    nsrc = 3 if hi and not sx else 2
    want = ["v"] * nsrc + ["num"] + (["pred"] if x else [])
    rest = ops[i:]
    if not _shape([("", "reg")] + rest, "d", *want):
        return None
    if hi and not sx and rest[2][1] != "regsrc":
        return None  # an immediate high word: not modelled
    a, b = rest[0][0], rest[1][0]
    c = rest[2][0] if nsrc == 3 else None
    n = rest[nsrc][0]
    pp = rest[-1][0] if x else None
    srcs = [(a, rest[0][1]), (b, rest[1][1])]
    neg = _negations(sel, srcs, rf, "-")
    inv = _negations(sel, srcs, rf, "~")
    if neg is None or inv is None:
        return None
    na, ia = neg.get(0, "0:1"), inv.get(0, "0:1")
    nb = neg.get(1, "0:1")
    body = (
        f"local na:1 = {na}; local ia:1 = {ia}; local nb:1 = {nb}; local n:4 = {n}:4;"
        # the operand exports -Ra or ~Ra: the plain Ra back
        f" local ra:4 = {a}:4; ra = zext(na) * (0 - ra) + zext(ia) * ~ra + zext(!na && !ia) * ra;"
    )
    if hi:
        hc = "ra s>> 31" if sx else f"{c}:4"
        body += f" local hc:4 = {hc}; local v:8 = (zext(hc) << 32) | zext(ra); local w:8 = v << zext(n); local t:4 = w(4);"
    else:
        body += " local t:4 = ra << n;"
    body += (
        " local m:1 = na || ia; local tt:8 = zext(m) * zext(~t) + zext(!m) * zext(t) + zext(na);"
        # Sb exports -Sb: ~Sb + 1 is that, plus 2^32 when Sb = 0
        f" local bb:4 = {b}:4; local tb:8 = zext(bb) + (zext(nb && (bb == 0)) << 32);"
        " local sm:8 = tt + tb"
    )
    if x:
        body += f" + zext({pp} != 0)"
    body += f"; {names[0]} = sm:4;"
    if pu:
        body += _pset(pu, "(sm >> 32) != 0", rf.get(pu), 0)
    return body


PROPOSED = {
    "IABS": iabs,
    "POPC": popc,
    "BREV": brev,
    "FLO": flo,
    "BMSK": bmsk,
    "SGXT": sgxt,
    "SEL": sel_,
    "PRMT": prmt,
    "ISETP": isetp,
    "IADD3": iadd3,
    "IMAD": imad,
    "LEA": lea,
}
