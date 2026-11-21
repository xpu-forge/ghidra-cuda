"""P-code templates for the sm_80 packed half-precision families HADD2,
HMUL2 and HFMA2, fitted on the A100.  Same
conventions as tpl_gpu_float: each is f(sel, ops, reg_fields=None) ->
str | None, None meaning "generic".

Rule (measured): each of the two lanes takes its source lanes as IEEE
halves (bfloat16 with .BF16_V2); a .F32 source is a float32 rounded toward
zero into the lane format; .H0_H0 / .H1_H1 broadcast one half; negate and
absolute value act on the lane's sign bit.  .FTZ (and .FMZ) flush denormal
source lanes to signed zeros, and flush a result that is tiny before
rounding (below the smallest normal once rounded to the format's precision
with an unbounded exponent) to a zero of the exact result's sign.  .FMZ: a
zero factor (after the flush) makes the product +0, even against an
infinity or NaN.  The exact sum / product / fused product-sum is rounded
once to nearest even.  .SAT clamps to [+0, 1]; NaN gives +0.  .RELU turns a
negative result into +0.  A NaN result lane is 0x7fff.  A .F32 destination
is lane 0's result widened to float32 (NaN: 0x7fffffff); otherwise Rd is
lane 1 << 16 | lane 0.

Ghidra's float operations round to nearest and know no flush-to-zero, so
every rounding here is explicit: halves widen exactly to doubles, a sum
or fused sum is split by an error-free transformation, rounded to odd in
the double and then packed into the 16-bit format by integer arithmetic."""

from __future__ import annotations

import re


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


def _terms(sel: dict, tok: str, field: str) -> str:
    c = sel.get(tok)
    if c is None:
        return ""
    return " || ".join(t for t in c.split(" || ") if f"(({field}:4 ==" in t)


def _first_fields(sel: dict, toks) -> set:
    """The leading field of every term of the tokens' selectors."""
    out = set()
    for tok in toks:
        c = sel.get(tok)
        if c is None or c in ("1:1", "0:1"):
            continue
        for t in c.split(" || "):
            m = re.match(r"\(\((pf_\d+_\d+):4 ==", t)
            if m:
                out.add(m.group(1))
            else:
                out.add("?")
    return out


# ---------------------------------------------------------------- integer packing
FORMATS = {"f16": (5, 10), "bf16": (8, 7), "f32": (8, 23), "f64": (11, 52)}
RN_ONLY = {"RZ": "0:1", "RM": "0:1", "RP": "0:1"}
RZ_ONLY = {"RZ": "1:1", "RM": "0:1", "RP": "0:1"}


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


def _dparts(x: str, k: str) -> str:
    """m<k>:16 = the significand of double x as an integer, e<k>:4 = its
    biased exponent (1 for denormals), so |x| = m * 2^(e - 1075)."""
    return (
        f" local t{k}:8 = ({x} >> 52) & 0x7ff; local e{k}:4 = t{k}:4;"
        f" local m{k}:16 = zext({x} & 0xfffffffffffff) | (zext(e{k} != 0) << 52);"
        f" e{k} = e{k} + zext(e{k} == 0);"
    )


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


# ---------------------------------------------------------------- packed halves
# sm_80 slots of the packed-half register sources: register field ->
# (negate/absolute group field, swizzle group field)
H_SLOTS = {
    "pf_24_31": ("pf_72_73", "pf_73_75"),
    "pf_32_39": ("pf_62_63", "pf_60_62"),
    "pf_64_71": ("pf_83_84", "pf_81_83"),
}
# tokens the template models; anything else printed by the form makes it generic
KNOWN = {
    "-",
    "|",
    "-|",
    "F32",
    "H0_H0",
    "H1_H1",
    "SAT",
    "FTZ",
    "FMZ",
    "BF16_V2",
    "RELU",
    "MMA",
    "reuse",
    "RZ",
    "PT",
}
REG_TOK = re.compile(r"^(R\d+|RZ|P\d|PT)$")
# the threshold below which a result is tiny before rounding: the
# smallest normal less half a unit of the format's precision
TINY = {
    "f16": "0x3f0ffe0000000000",  # 2^-14 - 2^-26
    "bf16": "0x380ff00000000000",
}  # 2^-126 - 2^-135
# the field group whose values print a .F32 destination (with .SAT)
DEST_F32_FIELDS = {"pf_77_78", "pf_76_78", "pf_78_78"}
ONE = {"f16": 0x3C00, "bf16": 0x3F80}
INF = {"f16": 0x7C00, "bf16": 0x7F80}


def _lanes(sel: dict, src, k: str, fmts: list[str]) -> tuple[str, set] | None:
    """Locals v0<k>, v1<k>:2 = the two lane patterns of a source (halves or
    bfloat16), swizzle, the .F32 conversion (toward zero) and negate /
    absolute value applied."""
    if src[0] == "imm":
        _, hi, lo = src
        return f" local v0{k}:2 = {lo}:2; local v1{k}:2 = {hi}:2;", set()
    _, name, f = src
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
    body += (
        f" local lo{k}:2 = x{k}:2; local hi{k}:2 = x{k}(2);"
        f" local s0{k}:1 = {h0}; local s1{k}:1 = {h1}; local sf{k}:1 = {fs};"
        f" local v0{k}:2 = zext(s1{k}) * hi{k} + zext(!s1{k}) * lo{k};"
        f" local v1{k}:2 = zext(s0{k}) * lo{k} + zext(!s0{k}) * hi{k};"
    )
    if fs != "0:1":
        # a float32 source, rounded toward zero into the lane format
        body += (
            f" local ey{k}:4 = (x{k} >> 23) & 0xff; local my{k}:4 = x{k} & 0x7fffff;"
            f" local sy{k}:2 = x{k}(2) & 0x8000; local ny{k}:1 = (ey{k} == 0xff) && (my{k} != 0);"
        )
        cv = []
        if "f16" in fmts:
            # finite: |x| >= 2^16 gives the largest half; a normal half keeps
            # 10 fraction bits; below 2^-14 the significand shifts into a denormal
            body += (
                f" local iy{k}:1 = (ey{k} == 0xff) && (my{k} == 0);"
                f" local by{k}:1 = !iy{k} && (ey{k} >= 143) && (ey{k} != 0xff);"
                f" local ry{k}:1 = (ey{k} >= 113) && (ey{k} < 143);"
                f" local dy{k}:4 = 126 - ey{k}; local zy{k}:1 = (ey{k} < 113) && (ey{k} != 0) && (dy{k} < 24);"
                f" local hy{k}:4 = zext(ry{k}) * (((ey{k} - 112) << 10) | (my{k} >> 13))"
                f" + zext(zy{k}) * ((my{k} | 0x800000) >> dy{k}) + zext(by{k}) * 0x7bff + zext(iy{k}) * 0x7c00;"
                f" local cf{k}:2 = (hy{k}:2 | sy{k});"
            )
            cv.append(f"cf{k}")
        if "bf16" in fmts:
            body += f" local cb{k}:2 = x{k}(2);"  # truncation keeps infinities
            cv.append(f"cb{k}")
        cvt = cv[0] if len(cv) == 1 else f"zext(!bfo) * {cv[0]} + zext(bfo) * {cv[1]}"
        body += (
            f" local cv{k}:2 = {cvt}; cv{k} = zext(!ny{k}) * cv{k} + zext(ny{k}) * 0x7fff;"
            f" v0{k} = zext(sf{k}) * cv{k} + zext(!sf{k}) * v0{k};"
            f" v1{k} = zext(sf{k}) * cv{k} + zext(!sf{k}) * v1{k};"
        )
    body += f" local ab{k}:1 = {ab}; local ng{k}:1 = {ng};"
    for j in "01":
        body += f" v{j}{k} = ((zext(!ab{k}) * v{j}{k}) | (zext(ab{k}) * (v{j}{k} & 0x7fff))) ^ (zext(ng{k}) << 15);"
    return body, {negf, swf}


def _rnarrow(x: str, y: str | None, fmt: str, k: str) -> str:
    """local f<k>:8 = x + y (doubles, the sum taken exactly) rounded to
    nearest even in fmt, denormals kept; nan<k>:1 the NaN test; ti<k>:1
    whether the exact sum is tiny before rounding (nonzero, below the
    smallest normal once rounded to the format's precision)."""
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
        f" local am{k}:8 = sm{k} & 0x7fffffffffffffff; local tt{k}:8 = {TINY[fmt]};"
        f" local tz{k}:1 = !nan(er{k}) && (er{k} f!= 0) && !su{k};"
        f" local tn{k}:1 = !nan{k} && (am{k} != 0) && ((am{k} f< tt{k}) || ((am{k} f== tt{k}) && tz{k}));"
    )
    body += _dparts(f"so{k}", f"x{k}") + f" local qx{k}:4 = ex{k} - 1075;"
    return body + _pack(f"mx{k}", f"qx{k}", f"sg{k}", fmt, RN_ONLY, k)


# On the A100 every .BF16_V2 word that also had .FTZ, .FMZ, .SAT or a .F32
# source (224 words) never completed; plain and .RELU .BF16_V2 words ran
# and match.  False: the bodies still give those encodings the bfloat16
# result the rule predicts (unverifiable).  True: every constructor that
# can hold such an encoding is left generic.
STRICT_BF16 = True

WHY: list = []  # the reason the last call left a form generic (fires.py)


def _no(reason: str):
    WHY[:] = [reason]
    return None


def harith(base: str, sel: dict, ops, reg_fields=None) -> str | None:
    """HADD2 / HMUL2 / HFMA2 [.F32] [.FTZ|.FMZ] [.SAT] [.RELU] [.BF16_V2]
    [.MMA] Rd, Ra, Sb[, Sc], fitted on the A100 (sm_80); see the module
    docstring.  Constant-bank and uniform-register sources are generic."""
    rf = reg_fields or {}
    names = [n for n, _ in ops]
    kinds = [k for _, k in ops]
    nsrc = 3 if base == "HFMA2" else 2
    WHY[:] = []
    if not ops or kinds[0] != "reg" or rf.get(names[0]) is None:
        return _no("destination is not a register with a field")
    for t in sel:
        if t not in KNOWN and not REG_TOK.match(t):
            return _no(f"token the template does not model: {t!r}")
    srcs, i = [], 1
    while i < len(ops):
        if kinds[i] == "num":
            if i + 1 >= len(ops) or kinds[i + 1] != "num":
                return _no("a single immediate where the instruction has two halves")
            srcs.append(("imm", names[i], names[i + 1]))  # printed: lane 1, lane 0
            i += 2
        elif kinds[i] in ("other", "reg") and rf.get(names[i]) in H_SLOTS:
            srcs.append(("reg", names[i], rf[names[i]]))
            i += 1
        elif kinds[i] == "pred":
            return _no("a predicate operand")
        elif rf.get(names[i]) is None:
            return _no(
                "a source the body cannot read (constant bank, uniform register or a fixed register)"
            )
        else:
            return _no(
                f"a source register field outside the sm_80 slots: {rf.get(names[i])}"
            )
    if len(srcs) != nsrc:
        return _no("operand count")
    if len({s[2] for s in srcs if s[0] == "reg"}) != sum(s[0] == "reg" for s in srcs):
        return _no("two sources in one register field")
    bfs = _tok(sel, "BF16_V2")
    if (
        STRICT_BF16
        and bfs != "0:1"
        and any(_tok(sel, t) != "0:1" for t in ("FTZ", "FMZ", "SAT", "F32"))
    ):
        return _no(
            "a .BF16_V2 encoding with .FTZ/.FMZ/.SAT/.F32, which never completed on the GPU"
        )
    fmts = ["f16"] if bfs == "0:1" else ["bf16"] if bfs == "1:1" else ["f16", "bf16"]
    S = {t: _tok(sel, t) for t in ("FTZ", "FMZ", "SAT", "RELU")}
    body, used = f" local bfo:1 = {bfs};", set()
    for k, src in zip("abc", srcs):
        r = _lanes(sel, src, k, fmts)
        body += r[0]
        used |= r[1]
    # .F32 printed by a group that is no used source's swizzle: the destination
    swz = {H_SLOTS[s[2]][1] for s in srcs if s[0] == "reg"}
    dterms = [
        t
        for t in (sel.get("F32") or "").split(" || ")
        if t and not any(f"(({f}:4" in t for f in swz)
    ]
    d32 = " || ".join(dterms) or "0:1"
    if sel.get("F32") == "1:1":
        return _no("a fixed .F32 whose operand the selectors do not say")
    allswz = {v[1] for v in H_SLOTS.values()}
    for t in dterms:
        fl = set(re.findall(r"\b(pf_\d+_\d+):4", t))
        if fl & allswz or not fl & DEST_F32_FIELDS:
            return _no(
                "a .F32 term in a field that is neither a used source swizzle nor the destination group"
            )
    # every modifier term must read a field the body accounts for
    dfields = _first_fields({"F32": d32}, ["F32"])
    if not _first_fields(sel, ["-", "|", "-|", "H0_H0", "H1_H1"]) <= used:
        return _no(
            "a negate/absolute/swizzle term in a field no source slot accounts for"
        )
    if not _first_fields(sel, ["F32"]) <= used | dfields:
        return _no("a .F32 term in an unaccounted field")
    body += (
        f" local d32:1 = {d32}; local fz:1 = ({S['FTZ']}) || ({S['FMZ']}); local fm:1 = {S['FMZ']};"
        f" local sat:1 = {S['SAT']}; local rl:1 = {S['RELU']};"
    )
    for j in "01":
        L = [f"v{j}{k}" for k in "abc"[:nsrc]]
        for x in L:  # .FTZ / .FMZ: a denormal source lane is a signed zero
            body += (
                f" local u{x}:1 = fz && ((zext(!bfo) * ({x} & 0x7c00) + zext(bfo) * ({x} & 0x7f80)) == 0);"
                f" {x} = zext(!u{x}) * {x} + zext(u{x}) * ({x} & 0x8000);"
            )
            body += _h2f(x, f"{x}") + (
                f" local g{x}2:4 = zext(!bfo) * g{x} + zext(bfo) * (zext({x}) << 16);"
                f" local w{x}:8 = float2float(g{x}2);"
            )
        if base == "HADD2":
            xx, yy = f"wv{j}a", f"wv{j}b"
        else:
            body += (
                f" local pp{j}:8 = wv{j}a f* wv{j}b;"
                # .FMZ: a zero factor makes the product +0, whatever the other
                f" local fq{j}:1 = fm && (((v{j}a & 0x7fff) == 0) || ((v{j}b & 0x7fff) == 0));"
                f" pp{j} = zext(!fq{j}) * pp{j};"
            )
            xx, yy = f"pp{j}", (f"wv{j}c" if base == "HFMA2" else None)
        rs = []
        for fmt in fmts:
            kk = f"{fmt}{j}"
            body += _rnarrow(xx, yy, fmt, kk)
            body += (
                f" local r{kk}:2 = f{kk}:2;"
                # .FTZ / .FMZ: a result tiny before rounding is a zero of its sign
                f" local dh{kk}:1 = fz && tn{kk};"
                f" r{kk} = zext(!dh{kk}) * r{kk} + zext(dh{kk}) * (zext(sg{kk}) << 15);"
                f" local sl{kk}:1 = sat && (nan{kk} || ((r{kk} >> 15) == 1));"
                f" local sth{kk}:1 = sat && !sl{kk} && ((r{kk} & 0x7fff) > {ONE[fmt]});"
                f" r{kk} = zext(!(sl{kk} || sth{kk})) * r{kk} + zext(sth{kk}) * {ONE[fmt]};"
                f" local rn{kk}:1 = rl && !nan{kk} && ((r{kk} >> 15) == 1); r{kk} = zext(!rn{kk}) * r{kk};"
                f" local nn{kk}:1 = nan{kk} && !sat;"
                f" r{kk} = zext(!nn{kk}) * r{kk} + zext(nn{kk}) * 0x7fff;"
            )
            rs.append(f"r{kk}")
        body += (
            f" local r{j}:2 = "
            + (rs[0] if len(rs) == 1 else f"zext(!bfo) * {rs[0]} + zext(bfo) * {rs[1]}")
            + ";"
        )
    # .F32: lane 0's result widened to a float
    body += _h2f("r0", "w") + (
        " local q0:4 = zext(!bfo) * gw + zext(bfo) * (zext(r0) << 16);"
        " local qn:1 = (q0 & 0x7fffffff) > 0x7f800000; q0 = zext(!qn) * q0 + zext(qn) * 0x7fffffff;"
    )
    body += (
        f" {names[0]} = zext(d32) * q0 + zext(!d32) * ((zext(r1) << 16) | zext(r0));"
    )
    return body


def hadd2(sel, ops, reg_fields=None):
    return harith("HADD2", sel, ops, reg_fields)


def hmul2(sel, ops, reg_fields=None):
    return harith("HMUL2", sel, ops, reg_fields)


def hfma2(sel, ops, reg_fields=None):
    return harith("HFMA2", sel, ops, reg_fields)


# families whose template matched every GPU observation
PROPOSED: dict = {
    "HADD2": hadd2,
    "HMUL2": hmul2,
    "HFMA2": hfma2,
}
