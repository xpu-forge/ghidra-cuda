"""SLEIGH p-code templates for memory, atomic, predicate and uniform-register
instructions, fitted on the A100 (sm_80) with the extended harness.

Conventions are those of tools/probe/semantics.py: a template is
f(sel, ops, reg_fields=None) -> str | None, sel maps a modifier token to a
p-code condition (_s), ops is [(operand table, kind)], reg_fields maps an
operand table to its raw register field.  Register file layout
(sass_base.sinc): R<n> at 4n, UR<n> at 0x400 + 4n, P<k> at 0x500 + k,
UP<k> at 0x510 + k.  None means "not modelled exactly here": the emitter then
keeps generic semantics.

PROPOSED maps a mnemonic to its template (to be merged into SELECTED).
"""

from __future__ import annotations

import re


def _s(sel: dict, t: str) -> str:
    return sel.get(t, "0:1")


def _pset(name: str, expr: str, f: str | None, k: int) -> str:
    if f is None:
        return f" {name} = {expr};"
    return f" local pv{k}:1 = {expr}; if ({f}:1 == 7) goto <np{k}>; {name} = pv{k}; <np{k}>"


VALUED = ("reg", "regsrc", "num", "cbuf")
MEMORY_ORDER = {  # tokens that change nothing a single thread can observe
    "E",
    "EF",
    "EL",
    "LU",
    "EU",
    "NA",
    "CONSTANT",
    "PRIVATE",
    "CTA",
    "STRONG",
    "SM",
    "GPU",
    "SYS",
    "MMIO",
    "VC",
}


def _prefix(rf: dict) -> str | None:
    """The emitter's raw-field prefix ("p" for pf_24_31)."""
    for v in rf.values():
        m = re.fullmatch(r"(\w*?)f_\d+_\d+", v)
        if m:
            return m.group(1)
    return None


def _fixed(sel: dict, toks) -> bool:
    """Every token in toks that the form can print is printed by every word
    of the form (its selector is the constant 1)."""
    return all(sel.get(t, "1:1") == "1:1" for t in toks)


def _uniform_form(sel: dict) -> bool:
    return any(k.endswith("+") or re.fullmatch(r"UR\d+|URZ", k) for k in sel)


def _shared_address(
    sel: dict, name: str, kind: str, rf: dict, tag: str
) -> tuple[str, str] | None:
    """p-code computing a 4-byte shared address into local sa<tag>, from an
    exported effective address (kind addr) or, for the scaled forms
    [Ra.X4/.X8/.X16+imm], from the raw fields: Ra * scale + sext(imm24)."""
    if kind == "addr":
        return f"local sa{tag}:4 = {name}:4;", f"sa{tag}"
    if kind != "other" or _uniform_form(sel):
        return None
    fa = rf.get(name)
    p = _prefix(rf)
    if p is None:
        return None
    if fa is None:
        # [RZ] or [imm]: no register operand, the encoding's Ra field
        # (pinned to RZ by the form) and offset field still say the address
        fa = f"{p}f_24_31"
    if not fa.endswith("f_24_31"):
        return None
    off = f"{p}f_40_63"
    return (
        f"local rao{tag}:4 = zext({fa}:1) * 4; local ra{tag}:4 = *[register]:4 rao{tag}; ra{tag} = ra{tag} * zext({fa}:1 != 255);"
        f" local sc{tag}:4 = 1 + zext({_s(sel, 'X4')}) * 3 + zext({_s(sel, 'X8')}) * 7 + zext({_s(sel, 'X16')}) * 15;"
        f" local of{tag}:4 = {off}; of{tag} = (of{tag} << 8) s>> 8;"
        f" local sa{tag}:4 = ra{tag} * sc{tag} + of{tag};",
        f"sa{tag}",
    )


WIDTHS = {
    "U8": (1, "zext"),
    "S8": (1, "sext"),
    "U16": (2, "zext"),
    "S16": (2, "sext"),
    "64": (8, None),
    "128": (16, None),
}


def _reserved(sel: dict) -> bool:
    """The form can print a reserved value (???n, INVALIDn): not modelled."""
    return any(("???" in k or "INVALID" in k) and v != "0:1" for k, v in sel.items())


def _width(sel: dict) -> tuple[int, str] | None:
    if _reserved(sel):
        return None
    present = [t for t in WIDTHS if t in sel]
    if not _fixed(sel, present) or len(present) > 1:
        return None
    return WIDTHS[present[0]] if present else (4, "zext")


def _width_paths(sel: dict) -> list[tuple[str, int, str]] | None:
    """For a form whose width group varies: (condition, bytes, extension) per
    width token it can print, plus the plain 32-bit access when none holds."""
    present = [t for t in WIDTHS if t in sel]
    if not present or _fixed(sel, present):
        return None
    return [(sel[t], *WIDTHS[t]) for t in present] + [("", 4, "zext")]


def _reserved_conds(sel: dict) -> list[str]:
    """Conditions for the reserved values of the form's groups (nvdisasm prints
    ???n): an invalid encoding the hardware refuses, given no effect here."""
    return [v for k, v in sel.items() if ("???" in k or "INVALID" in k) and v != "0:1"]


def lds(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """LDS[.U8|.S8|.U16|.S16|.64|.128] Rd, [Ra(.X4|.X8|.X16)(+imm)], fitted on
    the A100 (sm_80): address = Ra * scale + sext(imm24) (RZ reads 0); Rd
    (and Rd+1..Rd+3 for .64/.128) = the shared bytes there, little-endian,
    the narrow widths zero- or sign-extended.  An RZ destination writes
    nothing.  Forms with a uniform-register address part are left generic."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 2 or kinds[0] not in ("reg", "regsrc"):
        return None
    w = _width(sel)
    paths = None if w is not None else _width_paths(sel)
    if w is None and paths is None:
        return None
    a = _shared_address(sel, names[1], kinds[1], rf, "0")
    fd = rf.get(names[0])
    if a is None or fd is None:
        return None
    pre, sa = a
    if paths is not None:
        # one block per width the form can print, the plain 32-bit last
        body = pre + f" if ({fd}:1 == 255) goto <ldz>; local ro:4 = zext({fd}:1) * 4;"
        body += "".join(f" if ({c}) goto <ldz>;" for c in _reserved_conds(sel))
        for k, (c, _n, _e) in enumerate(paths[:-1]):
            body += f" if ({c}) goto <lw{k}>;"
        body += f" goto <lw{len(paths) - 1}>;"
        for k, (_c, n, ext) in enumerate(paths):
            body += f" <lw{k}>"
            if n < 4:
                body += f" {names[0]} = {ext}(*[shared]:{n} {sa});"
            elif n == 4:
                body += f" {names[0]} = *[shared]:4 {sa};"
            else:
                body += f" *[register]:{n} ro = *[shared]:{n} {sa};"
            body += " goto <ldz>;"
        return body + " <ldz>"
    n, ext = w
    body = pre + f" if ({fd}:1 == 255) goto <ldz>;"
    if n < 4:
        body += f" {names[0]} = {ext}(*[shared]:{n} {sa});"
    elif n == 4:
        body += f" {names[0]} = *[shared]:4 {sa};"
    else:
        body += (
            f" local ro:4 = zext({fd}:1) * 4; *[register]:{n} ro = *[shared]:{n} {sa};"
        )
    return body + " <ldz>"


def sts(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """STS[.U8|.S8|.U16|.S16|.64|.128] [Ra(.X4|.X8|.X16)(+imm)], Rb, fitted on
    the A100 (sm_80): address = Ra * scale + sext(imm24); the low 1/2/4 bytes
    of Rb, or Rb..Rb+1 / Rb..Rb+3, are stored little-endian (.S8/.S16 store
    like .U8/.U16).  RZ stores zeros.  Uniform-address forms: generic."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 2 or kinds[1] not in ("reg", "regsrc"):
        return None
    w = _width(sel)
    paths = None if w is not None else _width_paths(sel)
    if w is None and paths is None:
        return None
    a = _shared_address(sel, names[0], kinds[0], rf, "0")
    if a is None:
        return None
    pre, sa = a
    if paths is not None:
        fb = rf.get(names[1])
        if fb is None:
            return None
        body = pre + f" local ro:4 = zext({fb}:1) * 4; local zb:1 = {fb}:1 == 255;"
        body += "".join(f" if ({c}) goto <swd>;" for c in _reserved_conds(sel))
        for k, (c, _n, _e) in enumerate(paths[:-1]):
            body += f" if ({c}) goto <sw{k}>;"
        body += f" goto <sw{len(paths) - 1}>;"
        for k, (_c, n, _e) in enumerate(paths):
            body += f" <sw{k}>"
            if n <= 4:
                body += f" *[shared]:{n} {sa} = {names[1]}:{n};"
            else:
                body += (
                    f" local v{k}:{n} = *[register]:{n} ro; v{k} = zext(!zb) * v{k};"
                    f" *[shared]:{n} {sa} = v{k};"
                )
            body += " goto <swd>;"
        return body + " <swd>"
    n, _ext = w
    if n <= 4:
        return pre + f" *[shared]:{n} {sa} = {names[1]}:{n};"
    fb = rf.get(names[1])
    if fb is None:
        return None
    return (
        pre
        + f" local v:{n} = 0; if ({fb}:1 == 255) goto <stz>; local ro:4 = zext({fb}:1) * 4;"
        f" v = *[register]:{n} ro; <stz> *[shared]:{n} {sa} = v;"
    )


ATOM_OPS = ("ADD", "MIN", "MAX", "INC", "DEC", "AND", "OR", "XOR", "EXCH")
UNMODELLED_ATOM = (
    "F32",
    "F16x2",
    "F64",
    "FTZ",
    "RN",
    "SAFEADD",
    "ARRIVE",
    "POPC",
    "BF16x2",
    "64B",
)


def _atomic_body(sel, sp, a, d, fd, b, fb, c, fc, pd=None, fpd=None, wide_ok=True):
    """Load-operate-store at address a in space sp (one thread).  d/fd: the
    destination operand and its field (None: no destination); b/c: sources
    with fields (register pairs for 64-bit); pd/fpd: a predicate destination."""
    S = {t: _s(sel, t) for t in ATOM_OPS + ("CAS", "CAST", "S32", "64", "S64")}
    body = (
        f" local w64:1 = {S['64']} || {S['S64']}; local sg:1 = {S['S32']} || {S['S64']};"
        " local old:8 = 0; local bv:8 = 0; local cv:8 = 0;"
        " if (w64) goto <a64>;"
        f" old = zext(*[{sp}]:4 {a}); bv = zext({b}:4);"
    )
    if c is not None:
        body += f" cv = zext({c}:4);"
    body += " goto <aop>; <a64>"
    if wide_ok:
        body += f" old = *[{sp}]:8 {a};"
        body += f" if ({fb}:1 == 255) goto <bz>; local bo:4 = zext({fb}:1) * 4; bv = *[register]:8 bo; <bz>"
        if c is not None:
            body += f" if ({fc}:1 == 255) goto <cz>; local co:4 = zext({fc}:1) * 4; cv = *[register]:8 co; <cz>"
    body += (
        " <aop> local o4:4 = old:4; local b4:4 = bv:4;"
        " local lt:1 = (sg && w64 && (old s< bv)) || (sg && !w64 && (o4 s< b4)) || (!sg && (old < bv));"
        " local eq:1 = old == bv;"
        f" local nw:8 = zext({S['ADD']}) * (old + bv)"
        f" + zext({S['MIN']} && lt) * old + zext({S['MIN']} && !lt) * bv"
        f" + zext({S['MAX']} && lt) * bv + zext({S['MAX']} && !lt) * old"
        f" + zext({S['INC']} && !(old >= bv)) * (old + 1)"
        f" + zext({S['DEC']} && ((old == 0) || (old > bv))) * bv + zext({S['DEC']} && !((old == 0) || (old > bv))) * (old - 1)"
        f" + zext({S['AND']}) * (old & bv) + zext({S['OR']}) * (old | bv) + zext({S['XOR']}) * (old ^ bv)"
        f" + zext({S['EXCH']}) * bv"
        f" + zext(({S['CAS']} || {S['CAST']}) && eq) * cv + zext(({S['CAS']} || {S['CAST']}) && !eq) * old;"
        f" local res:8 = zext(!{S['CAST']}) * old + zext({S['CAST']} && eq);"
        " if (w64) goto <s64>;"
        f" *[{sp}]:4 {a} = nw:4;"
    )
    if d is not None:
        body += f" if ({fd}:1 == 255) goto <done>; {d} = res:4;"
    body += " goto <done>; <s64>"
    if wide_ok:
        body += f" *[{sp}]:8 {a} = nw;"
        if d is not None:
            body += f" if ({fd}:1 == 255) goto <done>; local dro:4 = zext({fd}:1) * 4; *[register]:8 dro = res;"
    body += " <done>"
    return body


def _atom_checks(sel) -> bool:
    if _reserved(sel):
        return False
    if any(t in sel and sel[t] != "0:1" for t in UNMODELLED_ATOM):
        return False
    return True


def atoms(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """ATOMS.<op>[.S32|.64] Rd, [Ra(.X4|.X8|.X16)(+imm)], Rb [, Rc], fitted on the A100
    (sm_80), one thread as load-operate-store: old = the shared word (or
    64-bit pair) at the address (as LDS); new = ADD old+b, MIN/MAX (signed
    with .S32, else unsigned), INC (old >= b ? 0 : old+1), DEC
    (old == 0 || old > b ? b : old-1), AND, OR, XOR, EXCH b, CAS
    (old == b ? c : old); the memory takes new; Rd (pair with .64) takes old,
    except CAST (and CAST.SPIN, which acts the same for one thread):
    Rd = (old == b), Rd+1 = 0 with .64.  An RZ destination
    writes nothing.  The GPU does not run .64 with ADD/MIN/MAX/INC/DEC/AND/
    OR/XOR nor INC/DEC.S32 (the kernel never finishes); the body still
    applies the rule there."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if (
        len(ops) not in (3, 4)
        or kinds[0] not in ("reg", "regsrc")
        or not _atom_checks(sel)
    ):
        return None
    if any(k not in ("reg", "regsrc") for k in kinds[2:]):
        return None
    cas = len(ops) == 4
    if cas != bool(sel.get("CAS") or sel.get("CAST")):
        return None
    a = _shared_address(sel, names[1], kinds[1], rf, "0")
    fd, fb = rf.get(names[0]), rf.get(names[2])
    fc = rf.get(names[3]) if cas else None
    if a is None or fd is None or fb is None or (cas and fc is None):
        return None
    pre, sa = a
    return pre + _atomic_body(
        sel, "shared", sa, names[0], fd, names[2], fb, names[3] if cas else None, fc
    )


PROPOSED = {
    "LDS": lds,
    "STS": sts,
    "ATOMS": atoms,
}


def _global_address(
    sel: dict, name: str, kind: str, rf: dict
) -> tuple[str, str] | None:
    """p-code computing an 8-byte global address into local ga.  The address
    table exports ea = Ra + imm (4 bytes).  Without .E the address is that
    32-bit value, zero-extended; with .E it is the register pair Ra+1:Ra plus
    the sign-extended offset (measured with LDG.E and ATOMG/ATOM/RED.E)."""
    if kind != "addr":
        return None
    e = _s(sel, "E")
    if e == "0:1":
        return f"local ga:8 = zext({name}:4);", "ga"
    fa = rf.get(name)
    if fa is None or not fa.endswith("f_24_31"):
        return None
    return (
        f"local ea4:4 = {name}:4; local gro:4 = zext({fa}:1) * 4; local gpr:8 = *[register]:8 gro;"
        f" local goff:4 = ea4 - gpr:4; local ge:1 = {e};"
        " local ga:8 = zext(ge) * (gpr + sext(goff)) + zext(!ge) * zext(ea4);",
        "ga",
    )


UNMODELLED_GLOBAL = UNMODELLED_ATOM


def _atom_global(
    sel: dict, ops: list[tuple[str, str]], reg_fields, pval: str
) -> str | None:
    """ATOMG / ATOM [.E].<op>[.S32|.64|.S64] Pu, Rd, [Ra(+imm)], Rb [, Rc],
    fitted on the A100 (sm_80), one thread as load-operate-store on global
    memory (ATOM's generic address is taken as global, as LD/ST are in
    semantics.py): the address is Ra + imm (32-bit, zero-extended) or, with
    .E, the pair Ra+1:Ra + imm; old = the word (pair with .64/.S64) there;
    new = ADD, MIN/MAX (signed with .S32/.S64), INC (old >= b ? 0 : old+1),
    DEC (old == 0 || old > b ? b : old-1), AND, OR, XOR, EXCH, CAS (old == b
    ? c : old); memory takes new, Rd (pair) takes old; Pu is cleared by ATOMG
    and set by ATOM (in every observation, all on global addresses).  An RZ destination writes nothing; PT is not written.
    Floating-point types, SAFEADD and the [Ra.U32+URb] forms are not
    modelled (generic).  The GPU does not run INC/DEC with .S32/.64/.S64,
    nor ADD/AND/OR/XOR/EXCH with .S64 (the kernel never finishes)."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if (
        len(ops) not in (4, 5)
        or kinds[0] != "pred"
        or kinds[1] not in ("reg", "regsrc")
    ):
        return None
    if not _atom_checks(sel) or any(k not in ("reg", "regsrc") for k in kinds[3:]):
        return None
    cas = len(ops) == 5
    if cas != bool(sel.get("CAS") or sel.get("CAST")) or sel.get("CAST"):
        return None
    a = _global_address(sel, names[2], kinds[2], rf)
    fd, fb = rf.get(names[1]), rf.get(names[3])
    fc = rf.get(names[4]) if cas else None
    fp = rf.get(names[0])
    if a is None or fd is None or fb is None or (cas and fc is None):
        return None
    pre, ga = a
    return (
        pre
        + _atomic_body(
            sel, "global", ga, names[1], fd, names[3], fb, names[4] if cas else None, fc
        )
        + _pset(names[0], pval, fp, 9)
    )


def atomg(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """ATOMG: see _atom_global; Pu = 0 (every observation)."""
    return _atom_global(sel, ops, reg_fields, "0:1")


def atom(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """ATOM (generic address, modelled as global): see _atom_global; Pu = 1
    (every observation, all on global addresses)."""
    return _atom_global(sel, ops, reg_fields, "1:1")


def red_global(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """RED [.E].<op>[.S32|.64|.S64] [Ra(+imm)], Rb, fitted on the A100 (sm_80):
    the memory update of ATOM (see _atom_global) with no register written."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 2 or kinds[1] not in ("reg", "regsrc") or not _atom_checks(sel):
        return None
    if sel.get("CAS") or sel.get("CAST"):
        return None
    a = _global_address(sel, names[0], kinds[0], rf)
    fb = rf.get(names[1])
    if a is None or fb is None:
        return None
    pre, ga = a
    return pre + _atomic_body(sel, "global", ga, None, None, names[1], fb, None, None)


# split the type and operation groups of the global atomics into one form per
# value, so the integer forms get a body and the float / SAFEADD forms stay
# generic (a form covering both could not)
SPLIT_BY_PROPOSED = {
    "ATOMG": {"F32", "F16x2", "F64", "SAFEADD"},
    "ATOM": {"F32", "F16x2", "F64", "SAFEADD"},
    "RED": {"F32", "F16x2", "F64", "SAFEADD"},
}

PROPOSED.update({"ATOMG": atomg, "ATOM": atom, "RED": red_global})


# ---- predicates and selects ----------------------------------------------------
def _cond_value(name: str, kind: str, rf: dict, tag: str) -> tuple[str, str] | None:
    """A 1-byte truth value of a PLOP3 input: a predicate (pred), or the sign
    bit of a register (Rn.SIGN / URn.SIGN, kind other, read through the
    register file from its field: 8 bits = R, 6 bits = UR; RZ / URZ read 0)."""
    if kind == "pred":
        return "", f"({name} != 0)"
    f = rf.get(name)
    if kind != "other" or f is None:
        return None
    m = re.fullmatch(r"\w*?f_(\d+)_(\d+)", f)
    if not m:
        return None
    width = int(m.group(2)) - int(m.group(1)) + 1
    if width == 8:
        return (
            f"local svo{tag}:4 = zext({f}:1) * 4; local sv{tag}:4 = *[register]:4 svo{tag}; local sn{tag}:1 = (sv{tag} s< 0) && ({f}:1 != 255);",
            f"sn{tag}",
        )
    if width == 6:
        return (
            f"local svo{tag}:4 = 0x400 + zext({f}:1) * 4; local sv{tag}:4 = *[register]:4 svo{tag}; local sn{tag}:1 = (sv{tag} s< 0) && ({f}:1 != 63);",
            f"sn{tag}",
        )
    return None


def plop3(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """PLOP3.LUT / UPLOP3.LUT Pu, Pv, A, B, C, lut, lut2 (PSETP renders as
    this), fitted on the A100 (sm_80): A, B, C are predicates (a ! inverts)
    or the sign bits of registers (Rn.SIGN, URn.SIGN; RZ reads 0);
    i = 4a + 2b + c; Pu = bit i of lut, Pv = bit i of lut2.  In the form
    Pa, Rb.SIGN, Pc (one register) encoding bit 67, which nvdisasm neither
    prints nor treats as part of the form, makes C the uniform predicate
    UP<n> (n = C's field; measured: with bit 67 set the GPU reads UP4 where
    nvdisasm shows P4)."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if (
        len(ops) != 7
        or kinds[0] != "pred"
        or kinds[1] != "pred"
        or kinds[5] != "num"
        or kinds[6] != "num"
    ):
        return None
    if _reserved(sel):
        return None
    pre, vals = "", []
    for j in range(3):
        cv = _cond_value(names[2 + j], kinds[2 + j], rf, str(j))
        if cv is None:
            return None
        pre += cv[0]
        vals.append(cv[1])
    if kinds[2:5] == ["pred", "other", "pred"]:
        # the one-register form: bit 67 (not printed by nvdisasm) makes C the
        # uniform predicate UP<n> named by C's field (68..70; 71 inverts)
        p = _prefix(rf)
        if p is None:
            return None
        f = f"{p}f_64_71"
        pre += (
            f" local cuo:4 = 0x510 + ((zext({f}:1) >> 4) & 7); local cu:1 = *[register]:1 cuo != 0;"
            f" cu = cu ^^ ((({f}:1) >> 7) != 0);"
            f" local cs:1 = (({f}:1 >> 3) & 1) != 0;"
            f" local cv:1 = (cs && cu) || (!cs && {vals[2]});"
        )
        vals[2] = "cv"
    body = (
        pre
        + f" local ix:4 = zext({vals[0]}) * 4 + zext({vals[1]}) * 2 + zext({vals[2]});"
        f" local l1:4 = {names[5]}:4; local l2:4 = {names[6]}:4;"
    )
    # Pv first, then Pu: when both name one predicate the GPU result is checked
    body += _pset(names[1], "((l2 >> ix) & 1) != 0", rf.get(names[1]), 1)
    body += _pset(names[0], "((l1 >> ix) & 1) != 0", rf.get(names[0]), 0)
    return body


def sel_select(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """SEL / USEL Rd, Ra, Sb, Pp, fitted on the A100 (sm_80): Rd = Pp ? Ra : Sb
    (a ! on Pp inverts it)."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 4 or kinds[0] not in ("reg", "regsrc") or kinds[3] != "pred":
        return None
    if not all(k in VALUED for k in kinds[1:3]):
        return None
    return (
        f"local p:1 = {names[3]} != 0; local a:4 = {names[1]}:4; local b:4 = {names[2]}:4;"
        f" {names[0]} = zext(p) * a + zext(!p) * b;"
    )


def umov(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """UMOV URd, Sb, fitted on the A100 (sm_80): URd = Sb."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 2 or kinds[0] not in ("reg", "regsrc") or kinds[1] not in VALUED:
        return None
    return f"{names[0]} = {names[1]}:4;"


PROPOSED.update(
    {
        "PLOP3": plop3,
        "UPLOP3": plop3,
        "SEL": sel_select,
        "USEL": sel_select,
        "UMOV": umov,
    }
)


def _byte_shift(sel: dict) -> str:
    """8 * n for .Bn (B1..B3), as a 4-byte p-code value."""
    return f"(zext({_s(sel, 'B1')}) * 8 + zext({_s(sel, 'B2')}) * 16 + zext({_s(sel, 'B3')}) * 24)"


def r2p(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """R2P PR, Ra[.Bn], Sb: fitted on the A100 (sm_80): with a = Ra >> 8n
    (n from .B1/.B2/.B3, else 0), every Pk (k = 0..6) whose bit k of Sb is
    set takes bit k of a; the others keep their value (the mask is not
    shifted).  RZ reads 0.  The two-operand form R2P PR, Ra (an immediate
    0xff nvdisasm does not print) is left generic."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if (
        len(ops) != 3
        or kinds[0] != "other"
        or kinds[1] != "other"
        or kinds[2] not in VALUED
    ):
        return None
    fa = rf.get(names[1])
    if fa is None or not fa.endswith("f_24_31") or _reserved(sel):
        return None
    body = (
        f"local ao:4 = zext({fa}:1) * 4; local a:4 = *[register]:4 ao; a = a * zext({fa}:1 != 255);"
        f" local sh:4 = {_byte_shift(sel)}; a = a >> sh; local m:4 = {names[2]}:4;"
    )
    for k in range(7):
        body += f" P{k} = (((m >> {k}) & 1) != 0 && ((a >> {k}) & 1) != 0) || (((m >> {k}) & 1) == 0 && P{k} != 0);"
    return body


def p2r(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """P2R Rd[.Bn], PR, Ra, Sb: fitted on the A100 (sm_80): with pr = P0..P6 as
    bits 0..6 (bit 7, PT, reads 0) and m = (Sb & 0xff) << 8n (n from
    .B1/.B2/.B3, else 0): Rd = (Ra & ~m) | ((pr << 8n) & m)."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 4 or kinds[0] not in ("reg", "regsrc") or kinds[1] != "other":
        return None
    if not all(k in VALUED for k in kinds[2:]) or _reserved(sel):
        return None
    pr = " | ".join(f"(zext(P{k} != 0) << {k})" for k in range(7))
    return (
        f"local pr:4 = {pr}; local sh:4 = {_byte_shift(sel)}; local m:4 = ({names[3]}:4 & 0xff) << sh;"
        f" local a:4 = {names[2]}:4; {names[0]} = (a & ~m) | ((pr << sh) & m);"
    )


def vote(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """VOTE / VOTEU .ANY|.ALL|.EQ [Rd,] Pd, Pp with one active thread, fitted on
    the A100 (sm_80, lane 0): Pd = Pp for ANY and ALL, 1 for EQ; the ballot
    Rd (VOTE: R, VOTEU: UR) = Pp ? 1 << laneid : 0 (only lane 0 measured,
    where it is Pp ? 1 : 0).  With more than one active thread the GPU
    combines the lanes: this body does not."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if _reserved(sel):
        return None
    body = ""
    if (
        len(ops) == 3
        and kinds[0] in ("reg", "regsrc")
        and kinds[1:] == ["pred", "pred"]
    ):
        fd = rf.get(names[0])
        if fd is None:
            return None
        m = re.fullmatch(r"\w*?f_(\d+)_(\d+)", fd)
        if not m:
            return None
        zero = 63 if int(m.group(2)) - int(m.group(1)) == 5 else 255  # URZ / RZ
        body = f"if ({fd}:1 == {zero}) goto <nob>; {names[0]} = zext({names[2]} != 0) << SR_LANEID; <nob>"
        names, kinds = names[1:], kinds[1:]
    elif len(ops) != 2 or kinds != ["pred", "pred"]:
        return None
    expr = f"({_s(sel, 'EQ')}) || (({_s(sel, 'ANY')} || {_s(sel, 'ALL')}) && ({names[1]} != 0))"
    return (body + _pset(names[0], expr, rf.get(names[0]), 0)).strip()


# VOTE/VOTEU are left out: the ballot and the predicate combine every
# active lane, which one thread's p-code cannot see (the A100 contradicts the
# one-lane body on random states)
PROPOSED.update({"R2P": r2p, "P2R": p2r})


def uldc(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """ULDC[.U8|.S8|.U16|.S16] URd, c[bank][off], fitted on the A100 (sm_80):
    URd = the constant bytes at off, little-endian, zero- or sign-extended
    (checked at c[0x0][0x118..0x11f] and c[0x0][0x160..0x167], the kernel
    parameter).  URZ writes nothing.  .64 (URd+1:URd = 8 bytes; measured
    the same way) needs more than the 4-byte constant the operand exports:
    left generic."""
    rf = reg_fields or {}
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 2 or kinds[0] not in ("reg", "regsrc") or kinds[1] != "cbuf":
        return None
    w = _width(sel)
    if w is None or w[0] > 4:
        return None
    n, ext = w
    fd = rf.get(names[0])
    if fd is None:
        return None
    val = f"{names[1]}:4" if n == 4 else f"{ext}({names[1]}:{n})"
    return f"if ({fd}:1 == 63) goto <nz>; {names[0]} = {val}; <nz>"


SPLIT_BY_PROPOSED["ULDC"] = {"U8", "S8", "U16", "S16", "64"}
PROPOSED["ULDC"] = uldc
