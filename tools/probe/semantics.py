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
  mod      a value under a sign, negation or absolute value the export
           leaves out (-R15, !P0, |R10|): data flow only, never a template
  other    anything else (display only)

Precise templates exist for the common families; every other instruction
still gets data flow: its first operand, if writable, is assigned a
per-mnemonic user operation over the remaining operands.
"""

from __future__ import annotations

import re

SPACE = {"G": "global", "S": "shared", "L": "local", "": "global"}
WRITABLE = ("reg", "pred")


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
    open_mods: bool = False,
) -> str:
    """Return the semantic statements (after `build pred_exec;`).

    `open_mods`: some modifier is printed by a sub-table, so the literal
    `mods` are not all of them (a `.64`, `.X` or `.WIDE` may be among the
    values): only control flow gets a precise template then."""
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
    if open_mods:
        return _generic(base, names, kinds, srcs, ops, ops_used, dest_ok())
    # ---- memory ---------------------------------------------------------
    m = re.match(r"^(LD|ST)([GSL]?)$", base)
    addr = next((n for n, k in ops if k in ("addr", "addr64")), None)
    addr64 = any(k == "addr64" for _, k in ops)
    # wider than a register: the hand-written grammar's register pairs and
    # quads are not modelled here
    if m and addr and width(mods) <= 4:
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
            if w < 4:
                return pre + f"{d} = {ext(mods)}(*[{sp}]:{w} {addr});"
            return pre + f"{d} = *[{sp}]:4 {addr};"
        if m.group(1) == "ST":
            val = next(
                (n for n, k in ops if k in ("reg", "regsrc") and n != addr), None
            )
            if val:
                if w < 4:
                    return pre + f"*[{sp}]:{w} {addr} = {val}:{w};"
                return pre + f"*[{sp}]:4 {addr} = {val};"
    if base in ("LDC", "ULDC") and dest_ok() and not mods:
        cb = next((n for n, k in ops if k == "cbuf"), None)
        if cb:
            return f"{names[0]} = {cb};"
    # ---- moves and simple arithmetic ------------------------------------
    if (
        base in ("MOV", "UMOV")
        and dest_ok()
        and len(srcs) >= 1
        and kinds[names.index(srcs[0])] != "mod"
    ):
        return f"{names[0]} = {srcs[0]};"
    if (
        base in ("IADD3", "UIADD3")
        and not mods
        and dest_ok()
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
        return len(ops) > n and all(k not in ("other", "mod") for k in kinds[1 : n + 1])

    if base in ("FADD",) and plain_float(mods) and dest_ok() and valued(2):
        return f"{names[0]} = {names[1]} f+ {names[2]};"
    if base in ("FMUL",) and plain_float(mods) and dest_ok() and valued(2):
        return f"{names[0]} = {names[1]} f* {names[2]};"
    if base in ("FFMA",) and plain_float(mods) and dest_ok() and valued(3):
        return f"{names[0]} = ({names[1]} f* {names[2]}) f+ {names[3]};"
    # ---- everything else: keep the data flow ------------------------------
    return _generic(base, names, kinds, srcs, ops, ops_used, dest_ok())


def _generic(base, names, kinds, srcs, ops, ops_used, dest_ok) -> str:
    op = pcodeop_name(base)
    ops_used.add(op)
    args = ", ".join(srcs)
    if dest_ok:
        return f"{names[0]} = {op}({args});"
    allargs = ", ".join(n for n, k in ops if k != "other")
    return f"{op}({allargs});"


def plain_float(mods) -> bool:
    """Only rounding and denormal modifiers (no .SAT clamp, no .F16 ...)."""
    return all(m in ("FTZ", "RN", "RM", "RP", "RZ") for m in mods)


def mods_has(mods, *xs):
    return any(x in mods for x in xs)
