"""P-code templates for sm_80 floating-point and conversion families, fitted
on the A100 (see REPORT.md).  Same conventions as semantics.py: each is
f(sel, ops, reg_fields=None) -> str | None, None meaning "generic".

Ghidra's float operations round to nearest even and know no flush-to-zero.
Every template therefore works on doubles where the 32-bit operation is
exact (sums and products of two floats; error-free transformations give the
exact remainder of a sum), rounds explicitly (round-to-odd for nearest,
compare-and-step for the directed modes) and writes the GPU's NaN, its
flush-to-zero and its saturation by integer tests on the bit patterns."""

from __future__ import annotations

VALUED = ("reg", "regsrc", "num", "cbuf", "lit")
WRITABLE = ("reg", "pred")


def _s(sel: dict, t: str) -> str:
    return sel.get(t, "0:1")


def _tok(sel: dict, t: str) -> str:
    """A modifier token's selector without the register-field tests that
    share its name (RZ is both a rounding mode and the zero register)."""
    c = sel.get(t)
    if c is None or c == "1:1":
        return c or "0:1"
    terms = [x for x in c.split(" || ") if "== 255)" not in x]
    return " || ".join(terms) if terms else "0:1"


def _pset(name: str, expr: str, f: str | None, k: int) -> str:
    if f is None:
        return f" {name} = {expr};"
    return f" local pv{k}:1 = {expr}; if ({f}:1 == 7) goto <np{k}>; {name} = pv{k}; <np{k}>"


# ---------------------------------------------------------------- helpers
def _flush32(v: str, cond: str, k: str) -> str:
    """v = signed zero when cond and v is a denormal (or zero)."""
    return (
        f" local fd{k}:1 = ({cond}) && (({v} & 0x7f800000) == 0);"
        f" {v} = zext(!fd{k}) * {v} + zext(fd{k}) * ({v} & 0x80000000);"
    )


def _round32(x: str, y: str | None, S: dict, exact_zero_rm: bool, k: str = "") -> str:
    """r{k}:4 = the float32 rounding of the exact x + y (8-byte doubles whose
    sum is computed exactly by an error-free transformation), in the mode
    the selectors S name (RN unless RM/RP/RZ)."""
    if y is None:  # a product, exact in double already
        head = f" local sm{k}:8 = {x}; local er{k}:8 = 0;"
    else:
        head = (
            f" local sm{k}:8 = {x} f+ {y}; local bv{k}:8 = sm{k} f- {x}; local av{k}:8 = sm{k} f- bv{k};"
            f" local er{k}:8 = ({x} f- av{k}) f+ ({y} f- bv{k});"
        )
    return (
        head
        # nearest: round to odd in double, then to float (53 >= 24 + 2 bits)
        + f" local ad{k}:1 = !nan(er{k}) && (er{k} f!= 0) && ((sm{k} & 1) == 0);"
        f" local su{k}:1 = ((sm{k} ^ er{k}) >> 63) == 0;"
        f" local so{k}:8 = sm{k} + zext(ad{k} && su{k}) - zext(ad{k} && !su{k});"
        f" local rn{k}:4 = float2float(so{k});"
        # directed: nearest of the double, stepped one unit toward the mode
        f" local r0{k}:4 = float2float(sm{k}); local w0{k}:8 = float2float(r0{k});"
        f" local gt{k}:1 = (w0{k} f> sm{k}) || ((w0{k} f== sm{k}) && (er{k} f< 0));"
        f" local lt{k}:1 = (w0{k} f< sm{k}) || ((w0{k} f== sm{k}) && (er{k} f> 0));"
        f" local ng{k}:1 = (r0{k} >> 31) == 1;"
        f" local mz{k}:1 = {S['RZ']}; local mm{k}:1 = {S['RM']}; local mp{k}:1 = {S['RP']};"
        f" local dn{k}:1 = (mz{k} && ((!ng{k} && gt{k}) || (ng{k} && lt{k}))) || (mm{k} && !ng{k} && gt{k}) || (mp{k} && ng{k} && lt{k});"
        f" local uq{k}:1 = (mm{k} && ng{k} && gt{k}) || (mp{k} && !ng{k} && lt{k});"
        f" local nr{k}:1 = !(mz{k} || mm{k} || mp{k});"
        f" local r{k}:4 = zext(nr{k}) * rn{k} + zext(!nr{k}) * (r0{k} + zext(uq{k}) - zext(dn{k}));"
        + (
            # an exact zero sum is -0 rounding down, unless both terms are +0
            f" local ez{k}:1 = mm{k} && (sm{k} f== 0) && !(({x} == 0) && ({y} == 0));"
            f" r{k} = zext(!ez{k}) * r{k} + zext(ez{k}) * 0x80000000;"
            if exact_zero_rm
            else ""
        )
    )


def _sat32(r: str, cond: str) -> str:
    """.SAT: clamp to [+0, 1.0]; NaN and every negative value give +0."""
    return (
        f" local sa:1 = {cond}; local sl:1 = nan({r}) || (({r} >> 31) == 1);"
        f" local sh:1 = !sl && ({r} f> 0x3f800000);"
        f" {r} = zext(!(sa && (sl || sh))) * {r} + zext(sa && sh) * 0x3f800000;"
    )


def _canon32(r: str) -> str:
    return f" local cn:1 = nan({r}); {r} = zext(!cn) * {r} + zext(cn) * 0x7fffffff;"


SCALES = (
    ("D8", "0x3fc0000000000000"),
    ("D4", "0x3fd0000000000000"),
    ("D2", "0x3fe0000000000000"),
    ("M2", "0x4000000000000000"),
    ("M4", "0x4010000000000000"),
    ("M8", "0x4020000000000000"),
)


def farith(
    base: str, sel: dict, ops: list[tuple[str, str]], reg_fields=None
) -> str | None:
    """FADD / FMUL / FFMA [.FTZ] [.FMZ] [.RM|.RP|.RZ] [.SAT] [.D8..M8], fitted
    on the A100 (sm_80): the exact sum, product (times the .D/.M power of
    two) or fused product-sum, rounded once in the instruction's mode; .FTZ
    flushes denormal sources and results to signed zero; .FMZ makes a
    product with a zero factor +0 or -0 (sign of the product) before the
    addition; .SAT clamps to [+0, 1]; a NaN result is 0x7fffffff."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if not ops or kinds[0] != "reg":
        return None
    nsrc = 3 if base == "FFMA" else 2
    if len(ops) != 1 + nsrc or not all(k in VALUED for k in kinds[1:]):
        return None
    S = {t: _tok(sel, t) for t in ("RZ", "RM", "RP", "FTZ", "SAT", "FMZ")}
    if S["FMZ"] != "0:1":  # .FMZ flushes as .FTZ does
        S["FTZ"] = f"({S['FTZ']}) || ({S['FMZ']})"
    src = names[1:]
    vs = ["va", "vb", "vc"][:nsrc]
    body = "".join(f" local {v}:4 = {n}:4;" for v, n in zip(vs, src))
    for v in vs:
        body += _flush32(v, S["FTZ"], v)
    body += "".join(f" local w{v[1]}:8 = float2float({v});" for v in vs)
    if base == "FADD":
        body += _round32("wa", "wb", S, True)
    else:
        body += " local px:8 = wa f* wb;"
        if S["FMZ"] != "0:1":
            body += (
                f" local fm:1 = ({S['FMZ']}) && ((va & 0x7fffffff) == 0 || (vb & 0x7fffffff) == 0);"
                " px = zext(!fm) * px;"
            )
        if base == "FMUL":
            if any(t in sel for t, _ in SCALES):
                sc = " + ".join(f"zext({_tok(sel, t)}) * {c}" for t, c in SCALES)
                none = " || ".join(_tok(sel, t) for t, _ in SCALES)
                body += f" local sc:8 = {sc} + zext(!({none})) * 0x3ff0000000000000; px = px f* sc;"
            body += _round32("px", None, S, False)
        else:
            body += _round32("px", "wc", S, True)
    # .FTZ: a result tiny after rounding (to 24 bits with an unbounded
    # exponent: the exact value scaled by 2^64 and rounded as a normal
    # float) becomes a zero of its sign
    if S["FTZ"] != "0:1":
        body += " local ts:8 = sm f* 0x43f0000000000000;"
        if base == "FMUL":
            body += _round32("ts", None, S, False, "t")
        else:
            body += " local te:8 = er f* 0x43f0000000000000;" + _round32(
                "ts", "te", S, False, "t"
            )
        body += (
            " local tn:1 = (sm f!= 0) && ((rt & 0x7fffffff) f< 0x20800000);"
            f" local fr:1 = ({S['FTZ']}) && tn; local sb:8 = sm >> 63; local sg:4 = sb:4;"
            " r = zext(!fr) * r + zext(fr) * (sg << 31);"
        )
    body += _sat32("r", S["SAT"]) if S["SAT"] != "0:1" else ""
    body += _canon32("r")
    return body + f" {names[0]} = r;"


def fadd(sel, ops, reg_fields=None):
    return farith("FADD", sel, ops, reg_fields)


def fmul(sel, ops, reg_fields=None):
    return farith("FMUL", sel, ops, reg_fields)


def ffma(sel, ops, reg_fields=None):
    return farith("FFMA", sel, ops, reg_fields)


# ---------------------------------------------------------------- comparisons
CMPS = (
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


def _fcmp(S: dict, a: str, b: str) -> str:
    """local c:1 = a <cmp> b, ordered (false on NaN) unless the U forms."""
    return (
        f" local lt:1 = {a} f< {b}; local eq:1 = {a} f== {b}; local gt:1 = {b} f< {a};"
        f" local un:1 = nan({a}) || nan({b});"
        f" local c:1 = ({S['LT']} && lt) || ({S['EQ']} && eq) || ({S['LE']} && (lt || eq))"
        f" || ({S['GT']} && gt) || ({S['NE']} && (lt || gt)) || ({S['GE']} && (gt || eq))"
        f" || ({S['NUM']} && !un) || ({S['NAN']} && un) || ({S['LTU']} && (lt || un))"
        f" || ({S['EQU']} && (eq || un)) || ({S['LEU']} && (lt || eq || un))"
        f" || ({S['GTU']} && (gt || un)) || ({S['NEU']} && !eq) || ({S['GEU']} && (gt || eq || un))"
        f" || ({S['T']});"
    )


def _bop(S: dict, x: str, p: str) -> str:
    return f"(({S['AND']}) && ({x} && {p})) || (({S['OR']}) && ({x} || {p})) || (({S['XOR']}) && ({x} ^^ {p}))"


def fsetp(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """FSETP.<cmp>[.FTZ].<bop> Pu, Pv, Ra, Sb, Pp, fitted on the A100 (sm_80):
    c = Ra <cmp> Sb as IEEE comparisons (the U forms also true when either
    is NaN), .FTZ comparing denormals as signed zeros; Pu = c bop Pp,
    Pv = !c bop Pp; Pu wins when both are one predicate."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 5 or kinds[0] != "pred" or kinds[1] != "pred" or kinds[4] != "pred":
        return None
    if not all(k in VALUED for k in kinds[2:4]) or not any(
        t in sel for t in ("AND", "OR", "XOR")
    ):
        return None
    if not any(t in sel for t in CMPS):
        return None
    S = {t: _tok(sel, t) for t in CMPS + ("AND", "OR", "XOR", "FTZ")}
    rf = reg_fields or {}
    body = f" local va:4 = {names[2]}:4; local vb:4 = {names[3]}:4;"
    body += _flush32("va", S["FTZ"], "a") + _flush32("vb", S["FTZ"], "b")
    body += _fcmp(S, "va", "vb")
    body += f" local p:1 = {names[4]} != 0; local n:1 = !c;"
    # Pv first: with one predicate as both destinations the GPU keeps Pu
    body += _pset(names[1], _bop(S, "n", "p"), rf.get(names[1]), 1)
    body += _pset(names[0], _bop(S, "c", "p"), rf.get(names[0]), 0)
    return body


def fset(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """FSET.BF.<cmp>[.FTZ].<bop> Rd, Ra, Sb, Pp, fitted on the A100 (sm_80):
    Rd = 1.0 when (Ra <cmp> Sb) bop Pp, else +0 (comparison as FSETP)."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 4 or kinds[0] != "reg" or kinds[3] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:3]) or not any(
        t in sel for t in ("AND", "OR", "XOR")
    ):
        return None
    if sel.get("BF") != "1:1" or not any(t in sel for t in CMPS):
        return None
    S = {t: _tok(sel, t) for t in CMPS + ("AND", "OR", "XOR", "FTZ")}
    body = f" local va:4 = {names[1]}:4; local vb:4 = {names[2]}:4;"
    body += _flush32("va", S["FTZ"], "a") + _flush32("vb", S["FTZ"], "b")
    body += _fcmp(S, "va", "vb")
    body += f" local p:1 = {names[3]} != 0; local q:1 = {_bop(S, 'c', 'p')};"
    return body + f" {names[0]} = zext(q) * 0x3f800000;"


def fmnmx(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """FMNMX[.FTZ][.NAN] Rd, Ra, Sb, Pp, fitted on the A100 (sm_80):
    Rd = min(Ra, Sb) when Pp, else max, with -0 below +0; a NaN source gives
    the other source (both NaN: 0x7fffffff); with .NAN any NaN source gives
    0x7fffffff; .FTZ flushes denormal sources first."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 4 or kinds[0] != "reg" or kinds[3] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:3]):
        return None
    S = {t: _tok(sel, t) for t in ("FTZ", "NAN")}
    body = f" local va:4 = {names[1]}:4; local vb:4 = {names[2]}:4;"
    body += _flush32("va", S["FTZ"], "a") + _flush32("vb", S["FTZ"], "b")
    body += (
        " local na:1 = nan(va); local nb:1 = nan(vb);"
        " local lt:1 = (va f< vb) || ((((va | vb) & 0x7fffffff) == 0) && ((va >> 31) == 1) && ((vb >> 31) == 0));"
        " local mn:4 = zext(lt) * va + zext(!lt) * vb; local mx:4 = zext(lt) * vb + zext(!lt) * va;"
        f" local p:1 = {names[3]} != 0; local r:4 = zext(p) * mn + zext(!p) * mx;"
        " r = zext(!na && !nb) * r + zext(na && !nb) * vb + zext(nb && !na) * va + zext(na && nb) * 0x7fffffff;"
        f" local nn:1 = ({S['NAN']}) && (na || nb); r = zext(!nn) * r + zext(nn) * 0x7fffffff;"
    )
    return body + f" {names[0]} = r;"


def fsel(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """FSEL[.FTZ] Rd, Ra, Sb, Pp, fitted on the A100 (sm_80): Rd = Pp ? Ra :
    Sb, bit for bit: a negated or absolute source has only its sign bit
    changed (a signalling NaN stays one), so register sources are read raw
    and their modifiers applied to the sign bit (sm_80 slot layout); .FTZ
    flushes a denormal to a zero of its sign."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    rf = reg_fields or {}
    if len(ops) != 4 or kinds[0] != "reg" or kinds[3] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:3]):
        return None
    S = {t: _tok(sel, t) for t in ("FTZ",)}
    used = set()
    body = ""
    for v, (n, k) in zip(("va", "vb"), ops[1:3]):
        f = rf.get(n)
        if f in SLOT_MODS and k in ("reg", "regsrc", "lit"):
            mf = SLOT_MODS[f]
            neg = " || ".join(
                x for x in (_terms(sel, "-", mf), _terms(sel, "-|", mf)) if x
            )
            ab = _terms(sel, "|", mf)
            body += (
                f" local o{v}:4 = zext({f}:1) * 4; local {v}:4 = *[register]:4 o{v};"
                f" {v} = zext({f}:1 != 255) * {v};"
            )
            if ab:
                body += f" local a{v}:1 = {ab}; {v} = zext(!a{v}) * {v} + zext(a{v}) * ({v} & 0x7fffffff);"
            if neg:
                body += f" local n{v}:1 = {neg}; {v} = {v} ^ (zext(n{v}) << 31);"
            used.add(mf)
        else:
            body += f" local {v}:4 = {n}:4;"
    if not _mod_fields(sel) <= used:
        return None  # a modifier on a source whose raw bits the body cannot read
    body += _flush32("va", S["FTZ"], "a") + _flush32("vb", S["FTZ"], "b")
    return (
        body
        + f" local p:1 = {names[3]} != 0; {names[0]} = zext(p) * va + zext(!p) * vb;"
    )


# ---------------------------------------------------------------- doubles
# sm_80 places a source's negate/absolute bits by its encoding slot: the
# register at bits 24-31 has them at 72-73, the one at 32-39 (or the
# immediate / constant slot) at 62-63, the one at 64-71 at 74-75.
SLOT_MODS = {"pf_24_31": "pf_72_73", "pf_32_39": "pf_62_63", "pf_64_71": "pf_74_75"}


def _terms(sel: dict, tok: str, field: str) -> str:
    c = sel.get(tok)
    if c is None:
        return ""
    return " || ".join(t for t in c.split(" || ") if f"({field}:4 ==" in t)


def _mod_fields(sel: dict) -> set:
    import re

    out = set()
    for tok in ("-", "|", "-|"):
        for t in (sel.get(tok) or "").split(" || "):
            m = re.match(r"\(\((pf_\d+_\d+):4 ==", t)
            if m:
                out.add(m.group(1))
    return out


def _dsrcs(sel: dict, ops, rf: dict, idx: list[int]) -> str | None:
    """Locals d<i>:8 = the 64-bit source i (a register pair, or the 8-byte
    immediate), with its negate/absolute value modifiers applied to the
    sign bit; None when a source is neither, or its modifier bits are not
    where the sm_80 slot layout puts them."""
    used = set()
    body = ""
    for i in idx:
        name, kind = ops[i]
        f = rf.get(name)
        if kind == "num" and f is None:
            body += f" local d{i}:8 = {name}:8; local r{i}:8 = d{i};"
            continue
        if f is None or f not in SLOT_MODS:
            return None
        body += (
            f" local ro{i}:4 = zext({f}:1) * 4; local d{i}:8 = *[register]:8 ro{i};"
            f" d{i} = zext({f}:1 != 255) * d{i}; local r{i}:8 = d{i};"
        )
        mf = SLOT_MODS[f]
        neg = " || ".join(x for x in (_terms(sel, "-", mf), _terms(sel, "-|", mf)) if x)
        ab = _terms(sel, "|", mf)
        if ab:
            body += f" local ab{i}:1 = {ab}; d{i} = zext(!ab{i}) * d{i} + zext(ab{i}) * (d{i} & 0x7fffffffffffffff);"
        if neg:
            body += f" local ng{i}:1 = {neg}; d{i} = d{i} ^ (zext(ng{i}) << 63);"
        if ab or neg:
            used.add(mf)
    if not _mod_fields(sel) <= used:
        return None
    return body


def _dwrite(ops, rf: dict, val: str) -> str | None:
    fd = rf.get(ops[0][0])
    if fd is None:
        return None
    return (
        f" local dz:1 = {fd}:1 == 255; if (dz) goto <done>;"
        f" local wro:4 = zext({fd}:1) * 4; *[register]:8 wro = {val}; <done>"
    )


DQNAN = "0xfff8000000000000"


def _dnan(r: str, idx: list[int]) -> str:
    """A NaN result is a NaN source as it sits in the registers (before
    negate/absolute value), quieted, the last of idx that is NaN (measured
    priority: Sb, then Sc, then Ra); with none, 0xfff8000000000000."""
    body = f" local cn:1 = nan({r}); local nv:8 = {DQNAN};"
    for i in idx:
        body += f" local nn{i}:1 = nan(r{i}); nv = zext(!nn{i}) * nv + zext(nn{i}) * (r{i} | 0x8000000000000);"
    return body + f" {r} = zext(!cn) * {r} + zext(cn) * nv;"


def _dstep(S: dict, r: str, gt: str, lt: str) -> str:
    """Step the double r (the nearest value) one unit toward the directed
    mode, given whether r is above (gt) or below (lt) the exact result."""
    return (
        f" local mz:1 = {S['RZ']}; local mm:1 = {S['RM']}; local mp:1 = {S['RP']};"
        f" local sg:1 = ({r} >> 63) == 1;"
        f" local dn:1 = (mz && ((!sg && {gt}) || (sg && {lt}))) || (mm && !sg && {gt}) || (mp && sg && {lt});"
        f" local uq:1 = (mm && sg && {gt}) || (mp && !sg && {lt});"
        f" {r} = {r} + zext(uq) - zext(dn);"
    )


def dadd(sel: dict, ops, reg_fields=None) -> str | None:
    """DADD[.RM|.RP|.RZ] Rd, Ra, Sb (register pairs or the high-word
    immediate), fitted on the A100 (sm_80): IEEE double sum rounded in the
    instruction's mode, denormals kept; a NaN result as _dnan says."""
    rf = reg_fields or {}
    if len(ops) != 3 or ops[0][1] != "reg":
        return None
    src = _dsrcs(sel, ops, rf, [1, 2])
    S = {t: _tok(sel, t) for t in ("RZ", "RM", "RP")}
    if src is None:
        return None
    body = src + (
        " local x:8 = d1; local y:8 = d2;"
        " local sm:8 = x f+ y; local bv:8 = sm f- x; local av:8 = sm f- bv;"
        " local er:8 = (x f- av) f+ (y f- bv);"
        # an overflow to infinity from finite sources is above (below) the exact sum
        " local fin:1 = !nan(x f- x) && !nan(y f- y);"
        " local ov:1 = fin && nan(sm f- sm);"
        " local gt:1 = (!ov && (er f< 0)) || (ov && ((sm >> 63) == 0));"
        " local lt:1 = (!ov && (er f> 0)) || (ov && ((sm >> 63) == 1));"
    )
    body += _dstep(S, "sm", "gt", "lt")
    body += (
        " local ez:1 = mm && (sm f== 0) && !((x == 0) && (y == 0));"
        " sm = zext(!ez) * sm + zext(ez) * 0x8000000000000000;"
    ) + _dnan("sm", [1, 2])
    w = _dwrite(ops, rf, "sm")
    return None if w is None else body + w


def _dparts(x: str, k: str) -> str:
    """m<k>:16 = the significand of double x as an integer, e<k>:4 = its
    biased exponent (1 for denormals), so |x| = m * 2^(e - 1075)."""
    return (
        f" local t{k}:8 = ({x} >> 52) & 0x7ff; local e{k}:4 = t{k}:4;"
        f" local m{k}:16 = zext({x} & 0xfffffffffffff) | (zext(e{k} != 0) << 52);"
        f" e{k} = e{k} + zext(e{k} == 0);"
    )


def dmul(sel: dict, ops, reg_fields=None) -> str | None:
    """DMUL[.RM|.RP|.RZ] Rd, Ra, Sb, fitted on the A100 (sm_80): the IEEE
    double product rounded in the instruction's mode, denormals kept; a NaN
    result as _dnan says.  The directed modes step the nearest
    product toward the mode when an integer comparison of the significands
    shows it inexact."""
    rf = reg_fields or {}
    if len(ops) != 3 or ops[0][1] != "reg":
        return None
    src = _dsrcs(sel, ops, rf, [1, 2])
    if src is None:
        return None
    S = {t: _tok(sel, t) for t in ("RZ", "RM", "RP")}
    body = src + " local xa:8 = d1; local xb:8 = d2; local p:8 = xa f* xb;"
    body += _dparts("xa", "a") + _dparts("xb", "b") + _dparts("p", "r")
    body += (
        " local pm:16 = ma * mb; local k:4 = ea + eb - er - 1075;"
        " local kn:1 = k s< 0; local kp:4 = zext(!kn) * k; local km:4 = zext(kn) * (0 - k);"
        " local lv:16 = pm << kp; local rv:16 = mr << km;"
        " local fin:1 = (ta != 0x7ff) && (tb != 0x7ff);"
        " local pz:1 = (p & 0x7fffffffffffffff) == 0; local pi:1 = tr == 0x7ff;"
        " local big:1 = fin && (pm != 0) && (pz || (!pi && (lv > rv)));"
        " local small:1 = fin && (pi || (!pz && (lv < rv)));"
        " local gt:1 = (((p >> 63) == 0) && small) || (((p >> 63) == 1) && big);"
        " local lt:1 = (((p >> 63) == 0) && big) || (((p >> 63) == 1) && small);"
    )
    body += _dstep(S, "p", "gt", "lt")
    body += _dnan("p", [1, 2])
    w = _dwrite(ops, rf, "p")
    return None if w is None else body + w


# ---------------------------------------------------------------- integer packing
FORMATS = {"f16": (5, 10), "bf16": (8, 7), "f32": (8, 23), "f64": (11, 52)}


def _pack(m: str, q: str, sg: str, fmt: str, S: dict, k: str, W: int = 16) -> str:
    """local f<k>:8 = the IEEE encoding in fmt of (-1)^sg * m * 2^q, rounded
    in the mode S names; m:16 an unsigned integer, q:4 a signed exponent.
    Integer operations only: exact for any m, any mode."""
    E, P = FORMATS[fmt]
    B = (1 << (E - 1)) - 1
    inf = ((1 << E) - 1) << P
    mx = inf - 1
    return (
        f" local n{k}:4 = lzcount({m}); local eu{k}:4 = {8 * W - 1} - n{k} + {q};"
        f" local lo{k}:1 = eu{k} s< {1 - B & 0xFFFFFFFF};"
        f" local L{k}:4 = zext(lo{k}) * {(1 - B - P) & 0xFFFFFFFF} + zext(!lo{k}) * (eu{k} - {P});"
        f" local sh{k}:4 = L{k} - {q}; local sp{k}:1 = 0 s< sh{k};"
        f" local s1{k}:4 = zext(sp{k}) * sh{k}; local s2{k}:4 = zext(!sp{k}) * (0 - sh{k});"
        f" local mt{k}:{W} = ({m} >> s1{k}) << s2{k};"
        f" local rm{k}:{W} = {m} - (({m} >> s1{k}) << s1{k});"
        f" local hf{k}:{W} = (zext(sp{k}) << s1{k}) >> 1;"
        f" local mz{k}:1 = {S['RZ']}; local mm{k}:1 = {S['RM']}; local mp{k}:1 = {S['RP']};"
        f" local nr{k}:1 = !(mz{k} || mm{k} || mp{k});"
        # a shift past the whole significand leaves less than half a unit
        f" local bs{k}:1 = {8 * W - 1} s< s1{k};"
        f" local up{k}:1 = (nr{k} && !bs{k} && ((rm{k} > hf{k}) || ((rm{k} == hf{k}) && (rm{k} != 0) && ((mt{k} & 1) == 1))))"
        f" || (rm{k} != 0 && ((mp{k} && !{sg}) || (mm{k} && {sg})));"
        f" mt{k} = mt{k} + zext(up{k});"
        f" local be{k}:4 = L{k} + {P + B - 1};"
        # a huge exponent (or none, for a zero significand) is taken apart first
        f" local big{k}:1 = (0 s< be{k}) && ({(1 << E) - 1} s<= be{k});"
        f" local bz{k}:4 = zext(!big{k} && (0 s< be{k})) * be{k};"
        f" local en{k}:{W} = (zext(bz{k}) << {P}) + mt{k};"
        f" local ov{k}:1 = big{k} || (en{k} >= {inf});"
        f" local ti{k}:1 = nr{k} || (mp{k} && !{sg}) || (mm{k} && {sg});"
        f" en{k} = zext(!ov{k}) * en{k} + zext(ov{k} && ti{k}) * {inf} + zext(ov{k} && !ti{k}) * {mx};"
        f" en{k} = zext({m} != 0) * en{k};"
        f" local f{k}:8 = en{k}:8 | (zext({sg}) << {E + P});"
    )


def i2f(sel: dict, ops, reg_fields=None) -> str | None:
    """I2F[.F16|.F64][.<int type>][.RM|.RP|.RZ] Rd, Sb, fitted on the A100
    (sm_80): the integer (S32 unless a type is printed; 8/16-bit types take
    the low bits, 64-bit types a register pair) converted to float32, half
    (in the low 16 bits) or double (a register pair), rounded in the
    instruction's mode.  Byte/half selected sources are not modelled."""
    rf = reg_fields or {}
    if len(ops) != 2 or ops[0][1] != "reg" or ops[1][1] not in ("reg", "regsrc", "num"):
        return None
    if any(t in sel for t in ("B1", "B2", "B3", "H1")):
        return None
    d, s = ops[0][0], ops[1][0]
    T = {
        t: _tok(sel, t)
        for t in (
            "U8",
            "S8",
            "U16",
            "S16",
            "U32",
            "S64",
            "U64",
            "F16",
            "F64",
            "RZ",
            "RM",
            "RP",
        )
    }
    wide = T["S64"] != "0:1" or T["U64"] != "0:1"
    body = f" local x:4 = {s}:4;"
    if wide:
        f = rf.get(s)
        if f not in SLOT_MODS:  # a general register (a uniform one lives elsewhere)
            return None
        body += (
            f" local ro:4 = zext({f}:1) * 4; local xw:8 = *[register]:8 ro;"
            f" xw = zext({f}:1 != 255) * xw;"
        )
    else:
        body += " local xw:8 = 0;"
    sel_v = [
        ("U8", "zext(x & 0xff)"),
        ("S8", "sext(x:1)"),
        ("U16", "zext(x & 0xffff)"),
        ("S16", "sext(x:2)"),
        ("U32", "zext(x)"),
        ("S64", "sext(xw)"),
        ("U64", "zext(xw)"),
    ]
    anyt = " || ".join(f"({T[t]})" for t, _ in sel_v)
    body += (
        " local iv:16 = "
        + " + ".join(f"zext({T[t]}) * {e}" for t, e in sel_v)
        + f" + zext(!({anyt})) * sext(x);"
        " local sg:1 = iv s< 0; local mg:16 = zext(!sg) * iv + zext(sg) * (0 - iv); local q0:4 = 0;"
    )
    S = {t: T[t] for t in ("RZ", "RM", "RP")}
    f16, f64 = T["F16"], T["F64"]
    body += _pack("mg", "q0", "sg", "f32", S, "s") + _pack(
        "mg", "q0", "sg", "f16", S, "h"
    )
    if f64 != "0:1":
        body += _pack("mg", "q0", "sg", "f64", S, "d")
        fd = rf.get(d)
        if fd is None:
            return None
        body += (
            f" local wd:1 = {f64}; if (!wd) goto <narrow>;"
            f" local dz:1 = {fd}:1 == 255; if (dz) goto <done>;"
            f" local wro:4 = zext({fd}:1) * 4; *[register]:8 wro = fd; goto <done>; <narrow>"
        )
    body += f" local hh:1 = {f16}; {d} = zext(hh) * fh:4 + zext(!hh) * fs:4;"
    if f64 != "0:1":
        body += " <done>"
    return body


def dfma(sel: dict, ops, reg_fields=None) -> str | None:
    """DFMA[.RM|.RP|.RZ] Rd, Ra, Sb, Sc, fitted on the A100 (sm_80): Ra * Sb
    + Sc computed exactly in 256-bit integers (a term lying wholly below a
    220-bit window under the larger one kept only as a sticky bit) and
    rounded once in the instruction's mode, denormals kept; infinities as
    IEEE; a NaN result as _dnan says."""
    rf = reg_fields or {}
    if len(ops) != 4 or ops[0][1] != "reg":
        return None
    src = _dsrcs(sel, ops, rf, [1, 2, 3])
    if src is None:
        return None
    S = {t: _tok(sel, t) for t in ("RZ", "RM", "RP")}
    body = src + " local xa:8 = d1; local xb:8 = d2; local xc:8 = d3;"
    body += _dparts("xa", "a") + _dparts("xb", "b") + _dparts("xc", "c")
    body += (
        " local sp:1 = ((xa ^ xb) >> 63) == 1; local sc:1 = (xc >> 63) == 1;"
        " local pm:32 = zext(ma * mb); local cm:32 = zext(mc);"
        # exponents of the least significant bits, and of the top bits
        " local lsp:4 = ea + eb - 2150; local lsc:4 = ec - 1075;"
        " local nzp:4 = lzcount(pm); local nzc:4 = lzcount(cm);"
        " local hip:4 = lsp + 256 - nzp; local hic:4 = lsc + 256 - nzc;"
        " local hpg:1 = ((hic s< hip) && (pm != 0)) || (cm == 0); local hi:4 = zext(hpg) * hip + zext(!hpg) * hic; local lw:4 = hi - 220;"
        # a term at or above the window's bottom is shifted up exactly; one
        # below it keeps a sticky bit
        " local up1:1 = lw s<= lsp; local u1:4 = zext(up1) * (lsp - lw); local v1:4 = zext(!up1) * (lw - lsp);"
        " local tq:32 = (pm << u1) >> v1; local st1:1 = !up1 && ((tq << v1) != pm); tq = tq | zext(st1);"
        " local up2:1 = lw s<= lsc; local u2:4 = zext(up2) * (lsc - lw); local v2:4 = zext(!up2) * (lw - lsc);"
        " local tr:32 = (cm << u2) >> v2; local st2:1 = !up2 && ((tr << v2) != cm); tr = tr | zext(st2);"
        " local zs:32 = zext(sp) * (0 - tq) + zext(!sp) * tq + zext(sc) * (0 - tr) + zext(!sc) * tr;"
        " local sg:1 = zs s< 0; local mg:32 = zext(!sg) * zs + zext(sg) * (0 - zs);"
    )
    body += _pack("mg", "lw", "sg", "f64", S, "f", 32)
    body += (
        # an exact zero: -0 rounding down, else +0, unless both terms are
        # zeros of one sign
        " local samez:1 = (pm == 0) && (cm == 0) && (sp == sc);"
        f" local mmz:1 = {S['RM']};"
        " local zsg:1 = (samez && sp) || (!samez && mmz);"
        " local zz:1 = mg == 0;"
        " local r:8 = zext(!zz) * ff + zext(zz) * (zext(zsg) << 63);"
        # infinities and invalid operations
        " local fa:8 = xa & 0x7fffffffffffffff; local fb:8 = xb & 0x7fffffffffffffff; local fc:8 = xc & 0x7fffffffffffffff;"
        " local pinf:1 = (fa == 0x7ff0000000000000) || (fb == 0x7ff0000000000000);"
        " local cinf:1 = fc == 0x7ff0000000000000;"
        " local inv:1 = ((fa == 0x7ff0000000000000) && (fb == 0)) || ((fb == 0x7ff0000000000000) && (fa == 0))"
        " || (pinf && cinf && (sp != sc));"
        " r = zext(!pinf && !cinf) * r + zext(pinf) * (0x7ff0000000000000 | (zext(sp) << 63)) + zext(!pinf && cinf) * xc;"
        " local anyn:1 = inv || nan(xa) || nan(xb) || nan(xc);"
        " r = zext(!anyn) * r + zext(anyn) * 0x7ff8000000000000;"
    )
    body += _dnan("r", [1, 3, 2])  # priority Sb, then Sc, then Ra
    w = _dwrite(ops, rf, "r")
    return None if w is None else body + w


def dsetp(sel: dict, ops, reg_fields=None) -> str | None:
    """DSETP.<cmp>.<bop> Pu, Pv, Ra, Sb, Pp, fitted on the A100 (sm_80): as
    FSETP on doubles (register pairs or the high-word immediate).  The
    comparisons nvdisasm prints as MIN and MAX are selections: c = "Ra is
    the minimum" (Ra not NaN, and Sb NaN or not below Ra, -0 below +0) or
    "Ra is the maximum" (Ra not NaN, and Sb NaN or Ra above Sb); then
    Pu = c bop Pp and Pv = both sources NaN."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    rf = reg_fields or {}
    if len(ops) != 5 or kinds[0] != "pred" or kinds[1] != "pred" or kinds[4] != "pred":
        return None
    if not any(t in sel for t in ("AND", "OR", "XOR")):
        return None
    src = _dsrcs(sel, ops, rf, [2, 3])
    if src is None:
        return None
    S = {t: _tok(sel, t) for t in CMPS + ("AND", "OR", "XOR", "MIN", "MAX")}
    body = src + _fcmp(S, "d2", "d3")
    body += (
        " local na:1 = nan(d2); local nb:1 = nan(d3);"
        " local zz:1 = ((d2 | d3) & 0x7fffffffffffffff) == 0;"
        " local tg:1 = gt || (zz && ((d2 >> 63) == 0) && ((d3 >> 63) == 1));"
        f" local smin:1 = {S['MIN']}; local smax:1 = {S['MAX']}; local mx:1 = smin || smax;"
        " c = (!mx && c) || (smin && !na && (nb || !tg)) || (smax && !na && (nb || tg));"
    )
    body += f" local p:1 = {names[4]} != 0; local n:1 = !c;"
    # Pv first: with one predicate as both destinations the GPU keeps Pu
    body += _pset(
        names[1],
        f"(mx && na && nb) || (!mx && ({_bop(S, 'n', 'p')}))",
        rf.get(names[1]),
        1,
    )
    body += _pset(names[0], _bop(S, "c", "p"), rf.get(names[0]), 0)
    return body


def _f32parts(x: str, k: str) -> str:
    """m<k>:16 significand integer, q<k>:4 exponent of its last bit,
    s<k>:1 sign, nn<k>/in<k>:1 NaN / infinity, of the float32 x:4."""
    return (
        f" local e{k}:4 = ({x} >> 23) & 0xff; local s{k}:1 = ({x} >> 31) == 1;"
        f" local m{k}:16 = zext({x} & 0x7fffff) | (zext(e{k} != 0) << 23);"
        f" local q{k}:4 = e{k} + zext(e{k} == 0) - 150;"
        f" local nn{k}:1 = (e{k} == 0xff) && (({x} & 0x7fffff) != 0);"
        f" local in{k}:1 = (e{k} == 0xff) && (({x} & 0x7fffff) == 0);"
    )


INT_RANGES = {  # token: (low, high) as 16-byte two's complement
    "U8": (0, 0xFF),
    "S8": (-0x80, 0x7F),
    "U16": (0, 0xFFFF),
    "S16": (-0x8000, 0x7FFF),
    "U32": (0, 0xFFFFFFFF),
    "S32": (-0x80000000, 0x7FFFFFFF),
    "U64": (0, (1 << 64) - 1),
    "S64": (-(1 << 63), (1 << 63) - 1),
}


def _c16(v: int) -> str:
    """A 16-byte constant: SLEIGH constants hold 64 bits, so a negative one
    is the sign extension of a sized 8-byte constant."""
    if v < 0:
        return f"sext({hex(v & ((1 << 64) - 1))}:8)"
    return hex(v)


def f2i(sel: dict, ops, reg_fields=None) -> str | None:
    """F2I[.FTZ][.NTZ][.<int type>][.F64][.FLOOR|.CEIL|.TRUNC] Rd, Sb, fitted
    on the A100 (sm_80): the float (double from a register pair with .F64)
    rounded to an integer (nearest even unless FLOOR/CEIL/TRUNC) and
    saturated to the type (S32 unless one is printed; 64-bit types write a
    register pair); NaN gives 0 (see REPORT.md for the fitted details)."""
    rf = reg_fields or {}
    if len(ops) != 2 or ops[0][1] != "reg" or ops[1][1] not in ("reg", "regsrc", "num"):
        return None
    if any(t in sel for t in ("F16", "H1")):
        return None
    d, s = ops[0][0], ops[1][0]
    T = {
        t: _tok(sel, t)
        for t in list(INT_RANGES) + ["F64", "FLOOR", "CEIL", "TRUNC", "FTZ", "NTZ"]
    }
    f64 = T["F64"]
    wide = T["S64"] != "0:1" or T["U64"] != "0:1"
    body = f" local xs:4 = {s}:4;" + _f32parts("xs", "s")
    if f64 != "0:1":
        f = rf.get(s)
        if f not in SLOT_MODS:  # a general register (a uniform one lives elsewhere)
            return None
        neg = " || ".join(x for x in (sel.get("-"), sel.get("-|")) if x) or "0:1"
        ab = sel.get("|", "0:1")
        body += (
            (
                f" local ro:4 = zext({f}:1) * 4; local xd:8 = *[register]:8 ro; xd = zext({f}:1 != 255) * xd;"
                f" local abd:1 = {ab}; xd = zext(!abd) * xd + zext(abd) * (xd & 0x7fffffffffffffff);"
                f" local ngd:1 = {neg}; xd = xd ^ (zext(ngd) << 63);"
            )
            + _dparts("xd", "d")
            + (
                " local qd:4 = ed - 1075; local sd:1 = (xd >> 63) == 1;"
                " local nnd:1 = (td == 0x7ff) && ((xd & 0xfffffffffffff) != 0);"
                " local ind:1 = (td == 0x7ff) && ((xd & 0xfffffffffffff) == 0);"
                " local dnd:1 = td == 0;"
                f" local wd:1 = {f64};"
                " local m:16 = zext(wd) * md + zext(!wd) * ms; local q:4 = zext(wd) * qd + zext(!wd) * qs;"
                " local sg:1 = (wd && sd) || (!wd && ss); local nn:1 = (wd && nnd) || (!wd && nns);"
                " local inf:1 = (wd && ind) || (!wd && ins); local dn:1 = (wd && dnd) || (!wd && (es == 0));"
            )
        )
    else:
        body += (
            " local m:16 = ms; local q:4 = qs; local sg:1 = ss; local nn:1 = nns; local inf:1 = ins;"
            " local dn:1 = es == 0;"
        )
    body += (
        f" local fz:1 = ({T['FTZ']}) && dn; m = zext(!fz) * m;"
        " local qn:1 = q s< 0; local sr:4 = zext(qn) * (0 - q); local sl:4 = zext(!qn) * q;"
        " local bl:4 = 128 - lzcount(m); local big:1 = inf || (!qn && (64 s< q + bl));"  # past 2^64
        " local iv:16 = (m >> sr) << sl; local rm:16 = m - ((m >> sr) << sr);"
        " local hf:16 = (zext(qn) << sr) >> 1; local bs:1 = 127 s< sr;"
        f" local fl:1 = {T['FLOOR']}; local ce:1 = {T['CEIL']}; local tr:1 = {T['TRUNC']};"
        " local rn:1 = !(fl || ce || tr);"
        " local up:1 = (rn && !bs && ((rm > hf) || ((rm == hf) && (rm != 0) && ((iv & 1) == 1))))"
        " || (rm != 0 && ((fl && sg) || (ce && !sg)));"
        " iv = iv + zext(up); local v:16 = zext(!sg) * iv + zext(sg) * (0 - iv);"
    )
    others = [t for t in INT_RANGES if t != "S32"]
    none = " || ".join(f"({T[t]})" for t in others)
    lo = (
        " + ".join(f"zext({T[t]}) * {_c16(INT_RANGES[t][0])}" for t in others)
        + f" + zext(!({none})) * {_c16(INT_RANGES['S32'][0])}"
    )
    hi = (
        " + ".join(f"zext({T[t]}) * {_c16(INT_RANGES[t][1])}" for t in others)
        + f" + zext(!({none})) * {_c16(INT_RANGES['S32'][1])}"
    )
    body += (
        f" local lo:16 = {lo}; local hi:16 = {hi};"
        " local ul:1 = big && sg; local uh:1 = big && !sg;"
        " v = zext(!(ul || uh || (v s< lo) || (hi s< v))) * v"
        " + zext(ul || (!uh && (v s< lo))) * lo + zext(uh || (!ul && (hi s< v))) * hi;"
        # a NaN gives the top bit of the type's width (0x80, 0x8000,
        # 0x80000000, 0x8000000000000000); with .NTZ it gives 0
        f" local nz:1 = {T['NTZ']};"
        f" local nb:16 = zext(({T['U8']}) || ({T['S8']})) * 0x80 + zext(({T['U16']}) || ({T['S16']})) * 0x8000"
        f" + zext(({T['S64']}) || ({T['U64']})) * 0x8000000000000000 + zext(!({none})) * 0x80000000"
        f" + zext({T['U32']}) * 0x80000000;"
        " v = zext(!nn) * v + zext(nn && !nz) * nb;"
    )
    if wide:
        fd = rf.get(d)
        if fd is None:
            return None
        w64 = f"({T['S64']}) || ({T['U64']})"
        body += (
            f" local w64:1 = {w64}; if (!w64) goto <narrow>;"
            f" local dz:1 = {fd}:1 == 255; if (dz) goto <done>;"
            f" local wro:4 = zext({fd}:1) * 4; *[register]:8 wro = v:8; goto <done>; <narrow>"
            f" {d} = v:4; <done>"
        )
        return body
    return body + f" {d} = v:4;"


def i2i(sel: dict, ops, reg_fields=None) -> str | None:
    """I2I.<U8|S8|U16|S16>.S32.SAT Rd, Sb, fitted on the A100 (sm_80): Sb as
    a signed 32-bit integer clamped to the type's range, written as a 32-bit
    two's complement value."""
    if len(ops) != 2 or ops[0][1] != "reg" or ops[1][1] not in VALUED:
        return None
    if sel.get("S32") != "1:1" or sel.get("SAT") != "1:1":
        return None
    T = {t: _tok(sel, t) for t in ("U8", "S8", "U16", "S16")}
    if all(v == "0:1" for v in T.values()):
        return None
    lo = " + ".join(f"zext({T[t]}) * {INT_RANGES[t][0] & 0xFFFFFFFF}" for t in T)
    hi = " + ".join(f"zext({T[t]}) * {INT_RANGES[t][1]}" for t in T)
    return (
        f" local x:4 = {ops[1][0]}:4; local lo:4 = {lo}; local hi:4 = {hi};"
        " local bl:1 = x s< lo; local bh:1 = hi s< x;"
        f" {ops[0][0]} = zext(!(bl || bh)) * x + zext(bl) * lo + zext(bh) * hi;"
    )


def f2fp(sel: dict, ops, reg_fields=None) -> str | None:
    """F2FP[.SATFINITE][.RELU][.BF16].PACK_AB Rd, Ra, Sb, fitted on the A100
    (sm_80): Rd = half(Ra) << 16 | half(Sb), each float32 rounded to nearest
    even as an IEEE half (bfloat16 with .BF16), see REPORT.md for NaN, .RELU
    and .SATFINITE.  .MERGE_C and .RS forms are not modelled."""
    if sel.get("PACK_AB") is None or any(t in sel for t in ("MERGE_C", "RS", "H1")):
        return None
    if len(ops) != 3 or ops[0][1] != "reg" or not all(k in VALUED for _, k in ops[1:]):
        return None
    if sel.get("PACK_AB") != "1:1":
        return None
    T = {t: _tok(sel, t) for t in ("BF16", "RELU", "SATFINITE")}
    RN = {"RZ": "0:1", "RM": "0:1", "RP": "0:1"}
    body = f" local bf:1 = {T['BF16']}; local rl:1 = {T['RELU']}; local sf:1 = {T['SATFINITE']};"
    for k, (n, _kind) in zip(("a", "b"), ops[1:]):
        body += f" local x{k}:4 = {n}:4;" + _f32parts(f"x{k}", k)
        body += _pack(f"m{k}", f"q{k}", f"s{k}", "f16", RN, f"h{k}") + _pack(
            f"m{k}", f"q{k}", f"s{k}", "bf16", RN, f"b{k}"
        )
        body += (
            f" local r{k}:2 = zext(!bf) * fh{k}:2 + zext(bf) * fb{k}:2;"
            f" local iv{k}:2 = zext(!bf) * 0x7c00 + zext(bf) * 0x7f80;"
            f" local mx{k}:2 = iv{k} - 1;"
            f" r{k} = zext(!in{k}) * r{k} + zext(in{k}) * (iv{k} | (zext(s{k}) << 15));"
            # .SATFINITE: an infinite result becomes the largest finite value
            f" local ii{k}:1 = (r{k} & 0x7fff) == iv{k};"
            f" r{k} = zext(!(sf && ii{k})) * r{k} + zext(sf && ii{k}) * (mx{k} | (zext(s{k}) << 15));"
            # .RELU: a negative value becomes +0
            f" r{k} = zext(!(rl && s{k})) * r{k};"
            f" local nq{k}:2 = zext(!bf) * 0x7fff + zext(bf) * 0x7fff;"
            f" r{k} = zext(!nn{k}) * r{k} + zext(nn{k}) * nq{k};"
        )
    return body + f" {ops[0][0]} = (zext(ra) << 16) | zext(rb);"


# ---------------------------------------------------------------- packed halves
# sm_80 slots of the packed-half sources: (register field, negate/absolute
# group field, swizzle group field)
H_SLOTS = {
    "pf_24_31": ("pf_72_73", "pf_73_75"),
    "pf_32_39": ("pf_62_63", "pf_60_62"),
    "pf_64_71": ("pf_83_84", "pf_81_83"),
}
B_SLOT = ("pf_62_63", "pf_60_62")  # an immediate in the second source's place


def _h2f(h: str, k: str) -> str:
    """local g<k>:4 = the float32 bits of the IEEE half h:2 (exact)."""
    return (
        f" local he{k}:4 = zext(({h} >> 10) & 0x1f); local hm{k}:4 = zext({h} & 0x3ff);"
        f" local hs{k}:4 = zext({h} >> 15) << 31;"
        f" local hz{k}:4 = lzcount(hm{k}) - 21;"  # shifts that normalise a denormal
        f" local dn{k}:1 = (he{k} == 0) && (hm{k} != 0);"
        f" local g{k}:4 = zext(he{k} == 0x1f) * (0x7f800000 | (hm{k} << 13))"
        f" + zext((he{k} != 0) && (he{k} != 0x1f)) * (((he{k} + 112) << 23) | (hm{k} << 13))"
        f" + zext(dn{k}) * (((113 - hz{k}) << 23) | (((hm{k} << hz{k}) & 0x3ff) << 13));"
        f" g{k} = g{k} | hs{k};"
    )


def _hsrc(
    sel: dict, name: str, kind: str, rf: dict, k: str, imm_hi: str | None = None
) -> str | None:
    """Locals l0<k>, l1<k>:4 = the float32 values of the two lanes of a packed
    source (halves, or bfloat16 with .BF16_V2; .H0_H0 / .H1_H1 broadcast one
    half, .F32 a float32), negate/absolute value applied to each lane."""
    if kind == "num" and imm_hi is not None:
        negf, swf = B_SLOT
        body = f" local x{k}:4 = (zext({imm_hi}:2) << 16) | zext({name}:2);"
    else:
        f = rf.get(name)
        if f is None or f not in H_SLOTS:
            return None
        negf, swf = H_SLOTS[f]
        body = f" local o{k}:4 = zext({f}:1) * 4; local x{k}:4 = *[register]:4 o{k}; x{k} = zext({f}:1 != 255) * x{k};"
    h0 = _terms(sel, "H0_H0", swf) or "0:1"
    h1 = _terms(sel, "H1_H1", swf) or "0:1"
    fs = _terms(sel, "F32", swf) or "0:1"
    ab = (
        " || ".join(
            x
            for x in (
                _terms(sel, "|", negf),
                _terms(sel, "|", swf),
                _terms(sel, "-|", negf),
            )
            if x
        )
        or "0:1"
    )
    ng = (
        " || ".join(x for x in (_terms(sel, "-", negf), _terms(sel, "-|", negf)) if x)
        or "0:1"
    )
    bf = _tok(sel, "BF16_V2")
    body += f" local lo{k}:2 = x{k}:2; local hi{k}:2 = x{k}(2);"
    body += _h2f(f"lo{k}", f"a{k}") + _h2f(f"hi{k}", f"b{k}")
    body += (
        f" local bf{k}:1 = {bf};"
        f" local p0{k}:4 = zext(!bf{k}) * ga{k} + zext(bf{k}) * (zext(lo{k}) << 16);"
        f" local p1{k}:4 = zext(!bf{k}) * gb{k} + zext(bf{k}) * (zext(hi{k}) << 16);"
        f" local s0{k}:1 = {h0}; local s1{k}:1 = {h1}; local sf{k}:1 = {fs};"
        f" local l0{k}:4 = zext(sf{k}) * x{k} + zext(!sf{k} && s1{k}) * p1{k} + zext(!sf{k} && !s1{k}) * p0{k};"
        f" local l1{k}:4 = zext(sf{k}) * x{k} + zext(!sf{k} && s0{k}) * p0{k} + zext(!sf{k} && !s0{k}) * p1{k};"
        f" local ab{k}:1 = {ab}; local ng{k}:1 = {ng};"
    )
    if F32_TO_HALF[0]:
        body += _f32parts(f"x{k}", f"y{k}") + _pack(
            f"my{k}", f"qy{k}", f"sy{k}", "f16", RN_ONLY, f"z{k}"
        )
        body += (
            (
                f" local hz{k}:2 = fz{k}:2; local nz{k}:1 = nny{k};"
                f" local iz{k}:1 = iny{k}; hz{k} = zext(!nz{k} && !iz{k}) * hz{k} + zext(nz{k}) * 0x7e00"
                f" + zext(iz{k}) * (0x7c00 | (zext(sy{k}) << 15));"
            )
            + _h2f(f"hz{k}", f"c{k}")
            + (
                f" l0{k} = zext(!sf{k}) * l0{k} + zext(sf{k}) * gc{k}; l1{k} = zext(!sf{k}) * l1{k} + zext(sf{k}) * gc{k};"
            )
        )
    body += (
        ""
        f" l0{k} = (zext(!ab{k}) * l0{k} + zext(ab{k}) * (l0{k} & 0x7fffffff)) ^ (zext(ng{k}) << 31);"
        f" l1{k} = (zext(!ab{k}) * l1{k} + zext(ab{k}) * (l1{k} & 0x7fffffff)) ^ (zext(ng{k}) << 31);"
    )
    used = {negf, swf}
    return body, used


RN_ONLY = {"RZ": "0:1", "RM": "0:1", "RP": "0:1"}
F32_TO_HALF = [True]


def _rnarrow(x: str, y: str | None, fmt: str, k: str) -> str:
    """local f<k>:8 = x + y (doubles, the sum taken exactly) rounded to
    nearest even in fmt (f16 / bf16 / f32), denormals kept; NaN left to the
    caller (nan<k>:1)."""
    if y is None:
        body = f" local sm{k}:8 = {x}; local er{k}:8 = 0;"
    else:
        body = (
            f" local sm{k}:8 = {x} f+ {y}; local bv{k}:8 = sm{k} f- {x}; local av{k}:8 = sm{k} f- bv{k};"
            f" local er{k}:8 = ({x} f- av{k}) f+ ({y} f- bv{k});"
        )
    body += (
        f" local ad{k}:1 = !nan(er{k}) && (er{k} f!= 0) && ((sm{k} & 1) == 0);"
        f" local su{k}:1 = ((sm{k} ^ er{k}) >> 63) == 0;"
        f" local so{k}:8 = sm{k} + zext(ad{k} && su{k}) - zext(ad{k} && !su{k});"
        f" local nan{k}:1 = nan(so{k}); local sg{k}:1 = (so{k} >> 63) == 1;"
    )
    body += _dparts(f"so{k}", f"x{k}") + f" local qx{k}:4 = ex{k} - 1075;"
    return body + _pack(f"mx{k}", f"qx{k}", f"sg{k}", fmt, RN_ONLY, k)


# families whose template matched every GPU observation (REPORT.md)
PROPOSED: dict = {
    "FADD": fadd,
    "FMUL": fmul,
    "FFMA": ffma,
    "FSETP": fsetp,
    "FSET": fset,
    "FMNMX": fmnmx,
    "FSEL": fsel,
    "DADD": dadd,
    "DMUL": dmul,
    "DFMA": dfma,
    "DSETP": dsetp,
    "F2I": f2i,
    "I2I": i2i,
    "F2FP": f2fp,
    "I2F": i2f,
}


def harith(base: str, sel: dict, ops, reg_fields=None) -> str | None:
    """NOT PROPOSED (mismatches remain, REPORT.md).  HADD2 / HMUL2 / HFMA2
    Rd, Ra, Sb[, Sc]: per lane, the exact sum,
    product or fused product-sum of the lanes' values rounded to nearest
    even as a half (bfloat16 with .BF16_V2), packed lane 1 above lane 0.
    Destination .F32, .FTZ, .FMZ, .SAT and .MMA as REPORT.md says."""
    rf = reg_fields or {}
    names = [n for n, _ in ops]
    kinds = [k for _, k in ops]
    nsrc = 3 if base == "HFMA2" else 2
    if not ops or kinds[0] != "reg" or "RELU" in sel:
        return None
    srcs, i = [], 1
    while i < len(ops):
        if kinds[i] == "num" and i + 1 < len(ops) and kinds[i + 1] == "num":
            srcs.append((names[i + 1], "num", names[i]))
            i += 2
        else:
            srcs.append((names[i], kinds[i], None))
            i += 1
    if len(srcs) != nsrc:
        return None
    body, used = "", set()
    for k, (n, kind, hi) in zip("abc", srcs):
        r = _hsrc(sel, n, kind, rf, k, hi)
        if r is None:
            return None
        body += r[0]
        used |= r[1]
    S = {t: _tok(sel, t) for t in ("FTZ", "FMZ", "SAT", "BF16_V2")}
    # .F32 printed by a group that is no source's swizzle: a float32 result
    swz = {v[1] for v in H_SLOTS.values()} | {B_SLOT[1]}
    dterms = [
        t
        for t in (sel.get("F32") or "").split(" || ")
        if t and not any(f"({f}:4" in t for f in swz)
    ]
    d32 = " || ".join(dterms) or "0:1"
    for f in _mod_fields(sel) - used:
        return None
    body += f" local bfo:1 = {S['BF16_V2']}; local d32:1 = {d32}; local fz:1 = {S['FTZ']}; local sat:1 = {S['SAT']};"
    for j in "01":
        L = [f"l{j}{k}" for k in "abc"[:nsrc]]
        for x in L:  # .FTZ: a denormal source lane (half, bfloat16 or float) is a zero
            body += (
                f" local u{x}:1 = fz && ((({x} & 0x7f800000) == 0) || (!bfo && !sf{x[-1]} && (({x} & 0x7fffffff) < 0x38800000)));"
                f" {x} = zext(!u{x}) * {x} + zext(u{x}) * ({x} & 0x80000000);"
            )
        body += "".join(
            f" local w{j}{k}:8 = float2float({x});" for k, x in zip("abc", L)
        )
        if base == "HADD2":
            x, y = f"w{j}a", f"w{j}b"
        else:
            body += f" local pp{j}:8 = w{j}a f* w{j}b;"
            if S["FMZ"] != "0:1":
                body += (
                    f" local fm{j}:1 = ({S['FMZ']}) && (((l{j}a & 0x7fffffff) == 0) || ((l{j}b & 0x7fffffff) == 0));"
                    f" pp{j} = zext(!fm{j}) * pp{j};"
                )
            x, y = f"pp{j}", (f"w{j}c" if base == "HFMA2" else None)
        body += _rnarrow(x, y, "f16", f"h{j}") + _rnarrow(x, y, "bf16", f"b{j}")
        body += (
            f" local r{j}:4 = zext(!bfo) * fh{j}:4 + zext(bfo) * fb{j}:4;"
            # .FTZ: a denormal result becomes a zero of its sign
            f" local dh{j}:1 = fz && ((zext(!bfo) * (r{j} & 0x7c00) + zext(bfo) * (r{j} & 0x7f80)) == 0);"
            f" r{j} = zext(!dh{j}) * r{j} + zext(dh{j}) * (r{j} & 0x8000);"
            # .SAT: clamp to [+0, 1]
            f" local one{j}:4 = zext(!bfo) * 0x3c00 + zext(bfo) * 0x3f80;"
            f" local sl{j}:1 = sat && (nanh{j} || ((r{j} >> 15) == 1)); local sh{j}:1 = sat && !sl{j} && ((r{j} & 0x7fff) > one{j});"
            f" r{j} = zext(!(sl{j} || sh{j})) * r{j} + zext(sh{j}) * one{j};"
            f" local nn{j}:1 = nanh{j} && !sat;"
            f" r{j} = zext(!nn{j}) * r{j} + zext(nn{j}) * 0x7fff;"
        )
    # .F32: lane 0's half result, widened to a float
    body += (
        " local rh:2 = r0:2;"
        + _h2f("rh", "w")
        + " local q0:4 = zext(!bfo) * gw + zext(bfo) * (r0 << 16);"
    )
    body += f" {names[0]} = zext(d32) * q0 + zext(!d32) * ((r1 << 16) | (r0 & 0xffff));"
    return body


def hadd2(sel, ops, reg_fields=None):
    return harith("HADD2", sel, ops, reg_fields)


def hmul2(sel, ops, reg_fields=None):
    return harith("HMUL2", sel, ops, reg_fields)


def hfma2(sel, ops, reg_fields=None):
    return harith("HFMA2", sel, ops, reg_fields)
