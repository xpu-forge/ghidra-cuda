"""P-code bodies for generated constructors.

Each generated constructor knows its literal mnemonic tokens and an operand
list of (table, kind) where kind is one of
  reg      general/uniform register (destination-safe export)
  regsrc   register source; RZ/URZ read as zero
  pred     predicate register
  num      immediate (exported constant)
  target   PC-relative code address (exported as a code location)
  cbuf     constant-bank load (exported memory reference)
  addr     effective address (exported value)
  lit      literal operand (RZ, PT ...)
  other    anything else (display only)

Precise templates exist for the common families; every other instruction
still gets data flow: its first operand, if writable, is assigned a
per-mnemonic user operation over the remaining operands.
"""

from __future__ import annotations

import os
import re

SPACE = {"G": "global", "S": "shared", "L": "local", "": "global"}
WRITABLE = ("reg", "pred")
VALUED = ("reg", "regsrc", "num", "cbuf")


WIDTH_TOKENS = {"U8", "S8", "U16", "S16", "32", "64", "128"}
MEMORY_RE = re.compile(r"^(LD|ST)([GSL]?)$")


def memory(base: str) -> bool:
    """A plain load or store, whose p-code the probe's operands determine."""
    return bool(MEMORY_RE.match(base))


# families split into one form per value of a group printing one of these
# tokens: the values write different registers, so no one body covers them
SPLIT_BY = {"IMAD": {"WIDE", "HI"}}
# the splits of the Maxwell/Pascal (64-bit word) languages: none of the
# templates' (they were fitted on sm_80 SASS, another instruction set)
SPLIT_BY_64 = {k: set(v) for k, v in SPLIT_BY.items()}


DENY_64 = ("SAT", "X", "CC", "RS", "LS", "D2", "D4", "D8", "M2", "M4", "M8")


_CONTRA: list | None = None


def contradicted_form(base: str, sel, mods) -> bool:
    """A form that can print a mnemonic whose template the A100 contradicted
    (hw_contradicted_sm80.json): no template, whatever its other values."""
    global _CONTRA
    if _CONTRA is None:
        import json
        from pathlib import Path

        f = Path(__file__).resolve().parent / "hw_contradicted_sm80.json"
        _CONTRA = (
            [m.split(".") for m in json.loads(f.read_text())] if f.exists() else []
        )
    have = set(mods or []) | set(sel or [])
    return any(c[0] == base and set(c[1:]) <= have for c in _CONTRA)


def templates_apply(arch: int | None) -> bool:
    """The templates (SELECTED) and the splits made for them hold for the
    128-bit-word architectures (sm_70 and later) only: Maxwell and Pascal
    give their operands and modifiers other meanings."""
    return arch is None or arch >= 70


def split_group(base: str, values: dict, arch: int | None = None) -> bool:
    """A group the emitter expands for this family: a memory access's width,
    or one of SPLIT_BY's tokens."""
    # PROBE_NO_WIDTH_SPLIT: a language near the 16 MiB limit whose hand-written
    # copies already model its loads and stores (sm_80) keeps them whole
    if (
        memory(base)
        and width_group(values)
        and not os.environ.get("PROBE_NO_WIDTH_SPLIT")
    ):
        return True
    if not templates_apply(arch):
        toks = set(SPLIT_BY_64.get(base, ()))
    else:
        toks = set(SPLIT_BY.get(base, ()))
        if not os.environ.get("PROBE_NO_WIDTH_SPLIT"):
            toks |= OPTIONAL_SPLIT_BY.get(base, set())
    return bool(toks) and any(
        t in toks for segs in values.values() for seg in segs for t in seg.split(".")
    )


def _mem_by_width(base, sel, ops, ops_used, reg_fields) -> str | None:
    """A load or store whose width group varies (no split: a language near the
    16 MiB limit): one block per width the form can print, each the fixed-width
    body; a reserved value (nvdisasm prints ???n, an invalid encoding) has no
    effect, and the plain 32-bit access is the last block."""
    mn = getattr(sel, "mn", set(sel))
    toks = [t for t in ("U8", "S8", "U16", "S16", "64", "128") if t in sel and t in mn]
    if not toks or any(sel[t] == "1:1" for t in toks):
        return None
    lits = [t for t in sel if sel.get(t) == "1:1" and t not in toks]
    reserved = [sel[t] for t in sel if ("???" in t or "INVALID" in t) and t in mn]
    paths = [(sel[t], [t]) for t in toks] + [("", [])]
    blocks = []
    for _c, extra in paths:
        b = body(base, lits + extra, ops, ops_used, False, reg_fields, None)
        if b.startswith(pcodeop_name(base)) or "sass_" in b or "CALLOTHER" in b:
            return None  # some width has no exact body: keep the form generic
        blocks.append(b)
    out = "".join(f" if ({c}) goto <mw_end>;" for c in reserved)
    out += "".join(f" if ({c}) goto <mw{k}>;" for k, (c, _e) in enumerate(paths[:-1]))
    out += f" goto <mw{len(paths) - 1}>;"
    for k, b in enumerate(blocks):
        # each block's locals get the block's number (they share one body)
        b = re.sub(r"\b(a8|a4|ro)\b", lambda x: f"{x.group(1)}_{k}", b)
        out += f" <mw{k}> {b} goto <mw_end>;"
    return out + " <mw_end>"


def width_group(values: dict) -> bool:
    """A modifier group whose values name an access width or sign."""
    return any(
        t in WIDTH_TOKENS
        for segs in values.values()
        for seg in segs
        for t in seg.split(".")
    )


def _s(sel: dict, t: str) -> str:
    """The selector of modifier token t: when the word has it (0 when no
    value of the form prints it)."""
    return sel.get(t, "0:1")


def _pset(name: str, expr: str, f: str | None, k: int) -> str:
    """Write a predicate operand, unless its field says PT (7): PT is a
    register in the language, and writing it would change what 'true' reads."""
    if f is None:
        return f" {name} = {expr};"
    return f" local pv{k}:1 = {expr}; if ({f}:1 == 7) goto <np{k}>; {name} = pv{k}; <np{k}>"


def isetp(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """ISETP.<cmp>[.U32].<bop> Pu, Pv, Ra, Sb, Pp: c = Ra <cmp> Sb, signed
    unless .U32; Pu = c <bop> Pp, Pv = !c <bop> Pp (checked on the A100,
    sm_80: Pu wins when Pu and Pv are one predicate)."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 5 or kinds[0] != "pred" or kinds[1] != "pred" or kinds[4] != "pred":
        return None
    if sel.get("EX") or not any(t in sel for t in ("AND", "OR", "XOR")):
        return None
    if not all(k in ("reg", "regsrc", "num", "cbuf") for k in kinds[2:4]):
        return None  # a source with no value to compare (display only)
    a, b = names[2], names[3]
    rf = reg_fields or {}
    S = {
        t: _s(sel, t)
        for t in ("LT", "EQ", "LE", "GT", "NE", "GE", "T", "U32", "AND", "OR", "XOR")
    }
    return (
        f"local a:4 = {a}:4; local b:4 = {b}:4; local u:1 = {S['U32']};"
        " local lt:1 = (u && (a < b)) || (!u && (a s< b)); local eq:1 = a == b;"
        f" local c:1 = ({S['LT']} && lt) || ({S['EQ']} && eq) || ({S['LE']} && (lt || eq))"
        f" || ({S['GT']} && !(lt || eq)) || ({S['NE']} && !eq) || ({S['GE']} && !lt) || {S['T']};"
        f" local p:1 = {names[4]} != 0; local n:1 = !c;"
        # Pv first: with one predicate as both destinations the GPU keeps Pu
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


def shf(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """SHF/USHF.<L|R>[.W].<U32|S32|U64|S64>[.HI] Rd, Ra, Sb, Rc, fitted on the
    A100 (sm_80): v = Rc:Ra; a count k = Sb masked to 31 (32-bit types) or 63
    with .W, else clamped at 32 or 64; Rd is the low word of v << k or
    v >> k (arithmetic for the signed types), the high word with .HI."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 4 or kinds[0] not in WRITABLE:
        return None
    if not all(k in ("reg", "regsrc", "num", "cbuf") for k in kinds[1:]):
        return None
    if not any(t in sel for t in ("L", "R")) or not any(
        t in sel for t in ("U32", "S32", "U64", "S64")
    ):
        return None
    S = {t: _s(sel, t) for t in ("L", "W", "HI", "S32", "S64", "U64")}
    return (
        f"local v:8 = (zext({names[3]}:4) << 32) | zext({names[1]}:4); local n:4 = {names[2]}:4;"
        f" local w64:1 = {S['S64']} || {S['U64']}; local sg:1 = {S['S32']} || {S['S64']};"
        f" local wr:1 = {S['W']}; local lim:4 = zext(w64) * 32 + 32; local m:4 = lim - 1;"
        " local cl:4 = zext(n < lim) * n + zext(n >= lim) * lim;"
        " local k:4 = zext(wr) * (n & m) + zext(!wr) * cl;"
        f" local lf:1 = {S['L']};"
        " local r:8 = zext(lf) * (v << k) + zext(!lf && sg) * (v s>> k) + zext(!lf && !sg) * (v >> k);"
        f" local hi:1 = {S['HI']};"
        f" {names[0]} = zext(hi) * r(4) + zext(!hi) * r:4;"
    )


def imnmx(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """IMNMX[.U32] Rd, Ra, Sb, Pp, fitted on the A100 (sm_80): Rd = min(Ra, Sb)
    when Pp, else max(Ra, Sb); signed unless .U32."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) != 4 or kinds[0] not in WRITABLE or kinds[3] != "pred":
        return None
    if not all(k in ("reg", "regsrc", "num", "cbuf") for k in kinds[1:3]):
        return None
    return (
        f"local a:4 = {names[1]}:4; local b:4 = {names[2]}:4; local u:1 = {_s(sel, 'U32')};"
        " local lt:1 = (u && (a < b)) || (!u && (a s< b));"
        " local mn:4 = zext(lt) * a + zext(!lt) * b; local mx:4 = zext(lt) * b + zext(!lt) * a;"
        f" local p:1 = {names[3]} != 0; {names[0]} = zext(p) * mn + zext(!p) * mx;"
    )


def lop3(sel: dict, ops: list[tuple[str, str]], reg_fields=None) -> str | None:
    """LOP3/ULOP3.LUT Rd, Ra, Sb, Rc, lut, Pp, fitted on the A100 (sm_80): bit i
    of Rd is bit (a_i b_i c_i) of the lookup table; Pp changes nothing.  A
    form writing a predicate first is not modelled."""
    kinds = [k for _, k in ops]
    names = [n for n, _ in ops]
    if len(ops) < 5 or kinds[0] not in WRITABLE or kinds[0] == "pred":
        return None
    if not all(k in VALUED for k in kinds[1:4]) or kinds[4] != "num":
        return None
    if any(k != "pred" for k in kinds[5:]):
        return None
    a, b, c, lut = names[1], names[2], names[3], names[4]
    # the table's bit for (a, b, c), selected bit by bit: the 8 minterms
    terms = []
    for v in range(8):
        x = "a" if v & 4 else "~a"
        y = "b" if v & 2 else "~b"
        z = "c" if v & 1 else "~c"
        terms.append(f"(({x} & {y} & {z}) & (0 - ((lt >> {v}) & 1)))")
    return (
        f"local a:4 = {a}:4; local b:4 = {b}:4; local c:4 = {c}:4; local lt:4 = {lut}:4;"
        f" {names[0]} = " + " | ".join(terms) + ";"
    )


# whether the last body() came from a GPU-checked template (SELECTED)
LAST_SELECTED = [False]

# families whose body follows from the modifier selectors, whatever groups print them
SELECTED: dict = {"SHF": shf, "USHF": shf, "IMNMX": imnmx, "LOP3": lop3, "ULOP3": lop3}
# where each template's evidence comes from, for the per-architecture coverage
# report: "gpu-sm80" fitted by running words on an A100; "ptx" from what ptxas
# compiles each PTX instruction to (no hardware)
EVIDENCE: dict = {k: "gpu-sm80" for k in SELECTED}


def pcodeop_name(base: str) -> str:
    return "sass_" + re.sub(r"[^A-Za-z0-9]", "_", base)


def width(mods: list[str]) -> int:
    for m, w in (("128", 16), ("64", 8), ("U8", 1), ("S8", 1), ("U16", 2), ("S16", 2)):
        if m in mods:
            return w
    return 4


def ext(mods: list[str]) -> str:
    return "sext" if ("S8" in mods or "S16" in mods) else "zext"


def body(
    base: str,
    mods: list[str],
    ops: list[tuple[str, str]],
    ops_used: set[str],
    variable_mods: bool = False,
    reg_fields: dict[str, str] | None = None,
    sel: dict[str, str] | None = None,
    arch: int | None = None,
) -> str:
    """Return the semantic statements (after `build pred_exec;`).

    arch: the form's architecture; the templates (SELECTED) apply only
    where templates_apply(arch).

    variable_mods: part of the mnemonic is a group (one form prints several
    modifiers), so mods does not say which one a word has: only control flow
    gets a precise template then.

    reg_fields: operand table -> raw field of its register, for accesses wider
    than one register (written or read through the register file)."""
    reg_fields = reg_fields or {}
    LAST_SELECTED[0] = False
    names = [n for n, _ in ops]
    kinds = [k for _, k in ops]
    srcs = [n for n, k in ops[1:] if k not in ("other",)]

    def dest_ok():
        return bool(ops) and kinds[0] in WRITABLE

    tgt = next((n for n, k in ops if k == "target"), None)
    # ---- control flow -------------------------------------------------
    if base in ("EXIT", "RET", "KILL"):
        return "return [pc];"
    if base in ("BRA", "JMP", "BRX", "JMX") and tgt:
        return f"goto {tgt};"
    if base in ("CALL", "JCAL", "CAL") and tgt:
        return f"call {tgt};"
    if base in ("BRA", "JMP", "BRX", "JMX"):
        dst = next((n for n, k in ops if k in ("reg", "regsrc")), None)
        if dst:
            return f"goto [{dst}];"
    if (
        base in SELECTED
        and sel is not None
        and templates_apply(arch)
        and not contradicted_form(base, sel, mods)
    ):
        r = SELECTED[base](sel, ops, reg_fields)
        if r is not None:
            LAST_SELECTED[0] = True
            return r
    if (
        variable_mods
        and memory(base)
        and sel is not None
        and not os.environ.get("PROBE_NO_MEM_BY_WIDTH")
    ):
        r = _mem_by_width(base, sel, ops, ops_used, reg_fields)
        if r is not None:
            return r
    if variable_mods:
        return generic(base, ops, ops_used)
    # ---- memory ---------------------------------------------------------
    m = MEMORY_RE.match(base)
    addr = next((n for n, k in ops if k in ("addr", "addr64")), None)
    addr64 = any(k == "addr64" for _, k in ops)
    # a 64-bit (.E) address held in one 32-bit register is more than one
    # exported value can say: generic semantics
    narrow_e = (
        m is not None and SPACE[m.group(2)] == "global" and "E" in mods and not addr64
    )
    # a predicate written first (LDG ... P4, R24, [R8]) says something the
    # probe has not modelled: generic semantics
    pred_out = bool(ops) and kinds[0] == "pred"
    if m and addr and not narrow_e and not pred_out:
        w = width(mods)
        sp = SPACE[m.group(2)]
        pre = ""
        if sp == "global" and not addr64:
            pre = f"local a8:8 = zext({addr}); "
            addr = "a8"
        elif sp != "global" and addr64:
            pre = f"local a4:4 = {addr}:4; "
            addr = "a4"
        if m.group(1) == "LD" and dest_ok():
            d = names[0]
            if w > 4:
                # a register pair or quad: written through the register file
                f = reg_fields.get(d)
                if f is None:
                    return generic(base, ops, ops_used)
                return (
                    pre
                    + f"local ro:4 = zext({f}:1) * 4; *[register]:{w} ro = *[{sp}]:{w} {addr};"
                )
            if w < 4:
                return pre + f"{d} = {ext(mods)}(*[{sp}]:{w} {addr});"
            return pre + f"{d} = *[{sp}]:4 {addr};"
        if m.group(1) == "ST":
            val = next(
                (n for n, k in ops if k in ("reg", "regsrc") and n != addr), None
            )
            if val:
                if w > 4:
                    f = reg_fields.get(val)
                    if f is None:
                        return generic(base, ops, ops_used)
                    return (
                        pre
                        + f"local ro:4 = zext({f}:1) * 4; *[{sp}]:{w} {addr} = *[register]:{w} ro;"
                    )
                if w < 4:
                    return pre + f"*[{sp}]:{w} {addr} = {val}:{w};"
                return pre + f"*[{sp}]:4 {addr} = {val};"
    if base in ("LDC", "ULDC") and dest_ok() and width(mods) == 4:
        cb = next((n for n, k in ops if k == "cbuf"), None)
        if cb:
            return f"{names[0]} = {cb};"
    # ---- moves and simple arithmetic ------------------------------------
    # (64-bit words) a modifier that changes the arithmetic (saturation, a
    # carry in or out, a scaled product) or what is written: the data flow
    # only, rather than a body that ignores it
    if not templates_apply(arch) and mods_has(mods, *DENY_64):
        return generic(base, ops, ops_used)
    if base in ("MOV", "UMOV") and dest_ok() and len(srcs) >= 1:
        return f"{names[0]} = {srcs[0]};"
    if (
        base in ("IADD3", "UIADD3")
        and dest_ok()
        and not mods_has(mods, "X")
        and len(ops) >= 4
        and all(k in ("regsrc", "num", "cbuf", "lit") for k in kinds[1:4])
    ):
        return f"{names[0]} = {names[1]} + {names[2]} + {names[3]};"
    if (
        base in ("IMAD", "UIMAD")
        and dest_ok()
        and len(ops) >= 4
        and not mods_has(mods, "WIDE", "HI", "X")
        and all(k in ("regsrc", "num", "cbuf", "lit") for k in kinds[1:4])
    ):
        if "MOV" in mods:
            return f"{names[0]} = {names[1]} * {names[2]} + {names[3]};"
        return f"{names[0]} = {names[1]} * {names[2]} + {names[3]};"

    def valued(n):
        """the first n source operands all export a value"""
        return len(ops) > n and all(k != "other" for k in kinds[1 : n + 1])

    if base in ("FADD",) and dest_ok() and valued(2):
        return f"{names[0]} = {names[1]} f+ {names[2]};"
    if base in ("FMUL",) and dest_ok() and valued(2):
        return f"{names[0]} = {names[1]} f* {names[2]};"
    if base in ("FFMA",) and dest_ok() and valued(3):
        return f"{names[0]} = ({names[1]} f* {names[2]}) f+ {names[3]};"
    # ---- everything else: keep the data flow ------------------------------
    return generic(base, ops, ops_used)


def generic(base: str, ops: list[tuple[str, str]], ops_used: set[str]) -> str:
    """The first operand, if writable, is assigned a per-mnemonic user
    operation over the remaining operands."""
    op = pcodeop_name(base)
    ops_used.add(op)
    srcs = [n for n, k in ops[1:] if k not in ("other",)]
    if ops and ops[0][1] in WRITABLE:
        return f"{ops[0][0]} = {op}({', '.join(srcs)});"
    allargs = ", ".join(n for n, k in ops if k != "other")
    return f"{op}({allargs});"


def mods_has(mods, *xs):
    return any(x in mods for x in xs)


import tpl_gpu_float as _FLT  # noqa: E402
import tpl_gpu_half as _HALF  # noqa: E402

# ---- templates fitted on the A100 (sm_80) and by compiler correspondence ----
# imported last: they use the helpers above
import tpl_gpu_int as _INT  # noqa: E402
import tpl_gpu_mem as _MEM  # noqa: E402
import tpl_ptx_bw as _BW  # noqa: E402


def _first(*fns):
    """The first of several templates that models the form."""

    def f(sel, ops, reg_fields=None):
        for fn in fns:
            r = fn(sel, ops, reg_fields)
            if r is not None:
                return r
        return None

    return f


def _isetp(sel, ops, reg_fields=None):
    """64-bit compares (.S64/.U64) by compiler correspondence; the rest
    (including .EX) fitted on the A100."""
    if any(t in sel for t in ("S64", "U64")):
        return _BW.isetp_bw(sel, ops, reg_fields)
    return _INT.isetp(sel, ops, reg_fields)


# the compiler-correspondence module builds on the 32-bit add: give it the
# version fitted on the A100 (the earlier one here had Pv win a shared
# predicate and misplaced a lone printed carry-out)
iadd3 = _INT.iadd3

for _k, _f in _BW.PROPOSED.items():
    SELECTED[_k] = _f
    EVIDENCE[_k] = "ptx"
for _mod in (_FLT, _HALF, _MEM, _INT):
    for _k, _f in _mod.PROPOSED.items():
        SELECTED[_k] = _f
        EVIDENCE[_k] = "gpu-sm80"
SELECTED["ISETP"] = _isetp
EVIDENCE["ISETP"] = "gpu-sm80 (64-bit: ptx)"
SELECTED["USEL"] = _first(_MEM.sel_select, _BW.sel_)
SELECTED["UIADD3"] = _BW.iadd3_bw
EVIDENCE["UIADD3"] = "ptx (rule also run on the A100)"
for _k, _v in _BW.PROPOSED_SPLIT_BY.items():
    SPLIT_BY.setdefault(_k, set()).update(_v)
# a language near the 16 MiB limit may leave named families to the build's
# hand-written copies (their templates are the largest bodies)
for _k in filter(None, os.environ.get("PROBE_SKIP_TEMPLATES", "").split(",")):
    SELECTED.pop(_k, None)

# splits a size-limited language (PROBE_NO_WIDTH_SPLIT) leaves out
OPTIONAL_SPLIT_BY: dict = {k: set(v) for k, v in _MEM.SPLIT_BY_PROPOSED.items()}
