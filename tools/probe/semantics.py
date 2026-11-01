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

import re

SPACE = {"G": "global", "S": "shared", "L": "local", "": "global"}
WRITABLE = ("reg", "pred")


WIDTH_TOKENS = {"U8", "S8", "U16", "S16", "32", "64", "128"}
MEMORY_RE = re.compile(r"^(LD|ST)([GSL]?)$")


def memory(base: str) -> bool:
    """A plain load or store, whose p-code the probe's operands determine."""
    return bool(MEMORY_RE.match(base))


def width_group(values: dict) -> bool:
    """A modifier group whose values name an access width or sign."""
    return any(
        t in WIDTH_TOKENS
        for segs in values.values()
        for seg in segs
        for t in seg.split(".")
    )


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
) -> str:
    """Return the semantic statements (after `build pred_exec;`).

    variable_mods: part of the mnemonic is a group (one form prints several
    modifiers), so mods does not say which one a word has: only control flow
    gets a precise template then.

    reg_fields: operand table -> raw field of its register, for accesses wider
    than one register (written or read through the register file)."""
    reg_fields = reg_fields or {}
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
