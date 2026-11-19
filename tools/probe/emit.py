"""Emit SLEIGH from probe models.

Produces two files for one architecture:
  <name>_fields.sinc   field definitions, @included inside the instruction token
  <name>.sinc          sub-tables and constructors

Every constructor carries the existing `pred_exec` guard sub-table so the
guard is decoded (and modelled) exactly as the hand-written grammar does it.
"""

from __future__ import annotations

import copy as _copy
import hashlib
import os
import re
import zlib
from dataclasses import dataclass, field

import model as M
import semantics as SEM

REGFILES = {
    "R": ([f"R{i}" for i in range(255)] + ["RZ"], 8),
    "UR": ([f"UR{i}" for i in range(63)] + ["URZ"], 6),
    "P": ([f"P{i}" for i in range(7)] + ["PT"], 3),
    "UP": ([f"UP{i}" for i in range(7)] + ["UPT"], 3),
    # Blackwell: 8-bit uniform-register field, URZ = 255 (UR63 is a real register)
    "UR8": ([f"UR{i}" for i in range(255)] + ["URZ"], 8),
    # Blackwell 6-bit uniform-register fields: 63 is UR63, not URZ
    "UR6B": ([f"UR{i}" for i in range(64)], 6),
}


UR8_EXTRA = [f"UR{i}" for i in range(63, 255)]  # not in the hand-written register file


def ranges_of(bits: list[int]) -> list[tuple[int, int]]:
    """Contiguous (lo, hi) runs of a sorted bit list, LSB first."""
    out = []
    for b in sorted(bits):
        if out and b == out[-1][1] + 1:
            out[-1] = (out[-1][0], b)
        else:
            out.append((b, b))
    return out


PCREL: dict[str, int] = {}  # quoted atom -> its PC-relative value at address 0


def q(s: str) -> str:
    pc = "\u00a7" in s
    s = s.replace("\u00a7", "")
    out = '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    hx = re.match(r"^(-?)0x([0-9a-fA-F]+)$", s)
    if pc and hx:
        PCREL[out] = int(hx.group(2), 16) * (-1 if hx.group(1) else 1)
    return out


def score(m: M.Model, n: int = 64) -> int:
    """How many random words of m's pattern m renders exactly."""
    import random

    rng = random.Random(m.seed)
    words = []
    for a in M._assigns(m, n, rng):
        words.append(m.word_for(a))
    res = M.nv.decode(m.arch, words)
    ok = 0
    for w, (k, t) in zip(words, res):
        p = m.predict(w)
        if k == "ok" and p is not None and M.canon(p) == M.canon(t):
            ok += 1
    return ok


def family(base: str) -> str:
    """'f' for 32-bit float operations, 'i' for integer ones: what a printed
    negation of a source operand means.  '' for the rest (64-bit and packed
    half operations among them, whose operands are wider than one register)."""
    if base in (
        "FADD",
        "FMUL",
        "FFMA",
        "FSETP",
        "FSET",
        "FMNMX",
        "FSEL",
        "FCHK",
        "FRND",
        "MUFU",
        "F2I",
        "F2F",
        "FSWZADD",
        "FCMP",
    ):
        return "f"
    if base in (
        "IADD3",
        "UIADD3",
        "IMAD",
        "UIMAD",
        "IMNMX",
        "UIMNMX",
        "ISETP",
        "UISETP",
        "ISET",
        "LEA",
        "ULEA",
        "IABS",
        "I2F",
        "ICMP",
        "IMUL",
        "IADD",
        "IADD32I",
        "IMAD32I",
        "ISCADD",
        "LOP3",
        "ULOP3",
        "LOP",
        "LOP32I",
        "POPC",
        "UPOPC",
        "FLO",
        "UFLO",
        "BREV",
        "UBREV",
        # a printed -R exports -R (their templates read it): compiler
        # correspondence, sm_100/103/120
        "VIADD",
        "UVIADD",
        "VIADDMNMX",
    ):
        return "i"
    return ""


def _cubes(vals: set, n: int) -> list[dict[int, int]]:
    """Cover a set of n-bit values exactly with sub-cubes, each given as
    {bit position: value} for the positions it holds constant."""

    def rec(vs: set, free: list[int], fixed: dict) -> list[dict]:
        if not vs:
            return []
        fixed = dict(fixed)
        for k in list(free):
            bs = {(v >> k) & 1 for v in vs}
            if len(bs) == 1:
                fixed[k] = bs.pop()
                free = [x for x in free if x != k]
        if len(vs) == 1 << len(free):
            return [fixed]
        k = free[-1]
        out = []
        for bv in (0, 1):
            sub = {v for v in vs if (v >> k) & 1 == bv}
            out += rec(sub, free[:-1], {**fixed, k: bv})
        return out

    return rec(set(vals), list(range(n)), {})


class _Selectors(dict):
    """Token -> p-code condition, each built on first read."""

    def __init__(self, build, tokens):
        super().__init__({t: None for t in tokens})
        self._build = build
        self.mn: set = set()  # tokens a mnemonic group prints

    def __getitem__(self, t):
        v = dict.__getitem__(self, t)
        if v is None:
            v = self._build(t)
            dict.__setitem__(self, t, v)
        return v

    def get(self, t, default=None):
        return self[t] if t in self else default

    def items(self):
        return [(t, self[t]) for t in self]

    def values(self):
        return [self[t] for t in self]


def _n_mn(m: M.Model) -> int:
    """The atom index where m's operands begin (the mnemonic is before it)."""
    first_space = m.text.find(" ")
    pos = 0
    for i, at in enumerate(m.skel):
        k = m.text.find(at, pos)
        if first_space >= 0 and k > first_space:
            return i
        pos = k + len(at)
    return len(m.skel)


def _base(m: M.Model) -> str:
    return m.skel[0] if m.skel else ""


def _splittable(g) -> bool:
    """A group can be split into one form per value only when every value
    has been seen and prints something.  A value that prints nothing (an
    optional operand, or a register such as PT that is omitted), or one the
    probe saw refused in one context but nvdisasm accepts in another (PT
    under a negation, !PT), would be lost with its piece."""
    if set(g.values) != set(range(1 << len(g.bits))):
        return False
    return all("".join(segs).strip() for segs in g.values.values())


@dataclass
class Emitter:
    prefix: str
    width: int = 128
    fields: dict[str, str] = field(default_factory=dict)  # name -> definition line
    attach: list[str] = field(default_factory=list)
    tables: dict[str, list[str]] = field(
        default_factory=dict
    )  # name -> constructor lines
    ctors: list[str] = field(default_factory=list)
    _attached: dict[str, str] = field(
        default_factory=dict
    )  # field name -> attach signature
    _reg_tables: set = field(default_factory=set)
    _num_tables: set = field(default_factory=set)
    _ureg_tables: set = field(default_factory=set)
    _target_tables: set = field(default_factory=set)
    _pred_tables: set = field(default_factory=set)
    _display_only: set = field(default_factory=set)
    _wide: set = field(default_factory=set)  # tables exporting 8 bytes
    _namelist: dict = field(default_factory=dict)  # group table -> (bits, render)
    _zero: dict = field(default_factory=dict)
    _reg_field: dict = field(default_factory=dict)
    _op_field: dict = field(default_factory=dict)  # operand table -> raw register field
    _num8: set = field(default_factory=set)  # 32-bit immediates exported as 8 bytes
    trusted: set = field(default_factory=set)  # tags with a GPU-checked template body
    opkind: dict = field(default_factory=dict)
    _wide: set = field(default_factory=set)  # tables exporting 8 bytes
    sem_override: dict = field(default_factory=dict)
    skip: set = field(default_factory=set)  # tags left out (pattern clashes)
    generic: set = field(default_factory=set)  # tags kept to generic semantics
    # tag -> [(hand-written root pattern, its body)] (see form)
    hwcopies: dict = field(default_factory=dict)
    # tag -> bits of a group to emit one constructor per value of, because
    # the hand-written grammar gives its values different semantics
    split: dict = field(default_factory=dict)
    # tag -> extra bit constraints: one more copy of the form, restricted to
    # the overlap with a form whose pattern SLEIGH cannot order against it
    extras: dict = field(default_factory=dict)
    models: dict = field(default_factory=dict)  # tag -> form-level model
    samples: dict = field(default_factory=dict)
    tags: list = field(default_factory=list)
    optabs_of: dict = field(default_factory=dict)
    pcodeops: set = field(default_factory=set)
    # 64-bit words (sm_5x/6x): control words share the opcode space, so a
    # form whose top four bits are zero matches only in an instruction slot
    ctrl_slot: bool = False

    # ---- fields -------------------------------------------------------
    def fld(self, lo: int, hi: int, kind: str = "") -> str:
        """kind '' raw, 's' signed raw, 'a<sig>' attached copy."""
        name = f"{self.prefix}f_{lo}_{hi}" + (f"_{kind}" if kind else "")
        if name not in self.fields:
            attr = " signed" if kind == "s" else ""
            self.fields[name] = f"    {name} = ({lo},{hi}){attr}"
        return name

    def constraint(self, bits: dict[int, int]) -> list[str]:
        out = []
        runs = []
        for lo, hi in ranges_of(list(bits)):
            # a token field is at most 64 bits wide: keep constraint fields short
            while hi - lo >= 32 or (lo < 64 <= hi):
                cut = min(lo + 31, 63 if lo < 64 <= hi else lo + 31)
                runs.append((lo, cut))
                lo = cut + 1
            runs.append((lo, hi))
        for lo, hi in runs:
            v = sum(bits[b] << (b - lo) for b in range(lo, hi + 1))
            out.append(f"{self.fld(lo, hi)}={v}")
        return out

    def value_constraint(self, gbits: list[int], v: int) -> list[str]:
        return self.constraint({b: (v >> k) & 1 for k, b in enumerate(gbits)})

    def selectors(self, m: M.Model, mods: list[str]) -> dict[str, str]:
        """Each modifier token of the form, as a p-code condition on the bits
        of the group that prints it ("1:1" when the mnemonic always has it).
        The tokens are found up front; a token's condition is built only when
        a template reads it (a group of registers or codes has hundreds of
        values, and most forms' templates read a handful of tokens)."""
        where: dict[str, list[tuple[list[int], int]]] = {}
        for g in m.groups:
            if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
                continue
            for v, segs in g.values.items():
                for t in {t for seg in segs for t in seg.split(".") if t}:
                    where.setdefault(t, []).append((g.bits, v))

        def cond(t: str) -> str:
            return " || ".join(
                "("
                + " && ".join(
                    "({}:4 == {})".format(*c.split("="))
                    for c in self.value_constraint(bits, v)
                )
                + ")"
                for bits, v in where[t]
            )

        out = _Selectors(cond, where)
        for t in mods:
            dict.__setitem__(out, t, "1:1")
        n_mn = _n_mn(m)
        out.mn = set(mods) | {
            t
            for g in m.groups
            if g.numeric is None
            and not getattr(g, "literal", False)
            and g.bits
            and g.segments
            and min(lo for lo, _ in g.segments) < n_mn
            for segs in g.values.values()
            for seg in segs
            for t in seg.split(".")
            if t
        }
        return out

    # ---- segment sub-tables ------------------------------------------
    def table(self, key: str, lines: list[str]) -> str:
        h = hashlib.sha1((key + "\n".join(lines)).encode()).hexdigest()[:10]
        name = f"{self.prefix}t_{h}"
        if name not in self.tables:
            self.tables[name] = [ln.replace("@T@", name) for ln in lines]
        return name

    def regfile_of(self, render: dict[int, str]):
        for rf, (names, nbits) in REGFILES.items():
            if all(names[v] == s for v, s in render.items() if v < len(names)) and all(
                v < len(names) for v in render
            ):
                return rf
        return None

    def segment_symbol(self, g: M.Group, si: int) -> str | None:
        """Sub-table (or attached field) that displays segment `si` of group g."""
        if getattr(g, "literal", False):
            t = g.values[0][si]
            return ("LIT:" + t) if t else "LIT:"
        rs = ranges_of(g.bits)
        if g.numeric is not None:
            r = g.numeric
            if (
                r.get("style") == "dec"
                and not r.get("float")
                and not r.get("pcrel")
                and len(rs) == 1
                and len(g.bits) <= 10
            ):
                # SLEIGH prints numbers in hex; a decimal one can only be an
                # attached name list
                lo, hi = rs[0]
                lst = [q(M.fmt_numeric(r, v)) for v in range(1 << len(g.bits))]
                fname = self.fld(
                    lo, hi, "n" + hashlib.sha1(repr(lst).encode()).hexdigest()[:6]
                )
                if fname not in self._attached:
                    self._attached[fname] = "names"
                    self.attach.append(f"attach names [ {fname} ] [ {' '.join(lst)} ];")
                return self.table(f"wrap{fname}", [f"@T@: {fname} is {fname} {{ }}"])
            if (
                r.get("style") == "dec"
                and not r.get("float")
                and not r.get("pcrel")
                and len(g.bits) <= 6
            ):
                # split over several bit ranges (UF2FP's ???<n> in bits 75-76
                # and 84-85): one constructor per value
                lines = []
                for v in range(1 << len(g.bits)):
                    cons = " & ".join(self.value_constraint(g.bits, v))
                    lines.append(f"@T@: {q(M.fmt_numeric(r, v))} is {cons} {{ }}")
                return self.table(f"dec{g.bits}{r}", lines)
            return self.numeric_table(g)
        render = {v: segs[si] for v, segs in g.values.items()}
        if not render:
            return None
        n = len(g.bits)
        contiguous = len(rs) == 1
        if contiguous and len(set(render.values())) > 1:
            rf = self.regfile_of(render)
            lo, hi = rs[0]
            pred_holes = rf in ("P", "UP") and len(render) < 1 << n
            if rf is not None and (
                len(render) + len(g.rejected) == 1 << n or pred_holes
            ):
                names, nb = REGFILES[rf]
                if nb == n:
                    fname = self.fld(lo, hi, "r" + rf.lower())
                    if fname not in self._attached:
                        self._attached[fname] = rf
                        self.attach.append(
                            f"attach variables [ {fname} ] [ {' '.join(names)} ];"
                        )
                    if pred_holes:
                        # a predicate value the model declines (nvdisasm leaves
                        # out PT, or prints it elsewhere) must not decode as the
                        # register: one constructor per value the form prints
                        raw = self.fld(lo, hi)
                        t = self.table(
                            f"wrapp{fname}{sorted(render)}",
                            [
                                f"@T@: {fname} is {fname} & {raw}={v} {{ export {fname}; }}"
                                for v in sorted(render)
                            ],
                        )
                    else:
                        # values split off as alias children need no exclusion
                        # here: the children pin those bits, so SLEIGH prefers
                        # them anyway.  (A `!=` constraint would expand to every
                        # other value.)
                        t = self.table(
                            f"wrap{fname}",
                            [f"@T@: {fname} is {fname} {{ export {fname}; }}"],
                        )
                    (
                        self._ureg_tables
                        if rf in ("UR", "UR8", "UR6B")
                        else self._reg_tables
                    ).add(t)
                    self._reg_field[t] = (lo, hi)
                    if rf in ("P", "UP"):
                        self._pred_tables.add(t)
                    if rf in ("R", "UR", "UR8", "UR6B"):
                        raw = self.fld(lo, hi)
                        zero = len(names) - 1
                        z = self.table(
                            f"zero{fname}",
                            [
                                f"@T@: {fname} is {fname} & {raw}={zero} {{ export 0:4; }}",
                                f"@T@: {fname} is {fname} {{ export {fname}; }}",
                            ],
                        )
                        self._zero[t] = z
                        self._reg_field[z] = (lo, hi)
                        (
                            self._ureg_tables
                            if rf in ("UR", "UR8", "UR6B")
                            else self._reg_tables
                        ).add(z)
                    return t
            # an attached name list with holes still matches the hole values
            # and then fails to resolve, so the word decodes as nothing rather
            # than falling through to another form: enumerate instead
            if n <= 10 and len(render) == 1 << n:
                fname = self.fld(
                    lo,
                    hi,
                    "n"
                    + hashlib.sha1(repr(sorted(render.items())).encode()).hexdigest()[
                        :6
                    ],
                )
                if fname not in self._attached:
                    self._attached[fname] = "names"
                    lst = [q(render[v]) if v in render else "_" for v in range(1 << n)]
                    self.attach.append(f"attach names [ {fname} ] [ {' '.join(lst)} ];")
                reg = self._reserved_regfile(render, n)
                if reg is not None:
                    # register names with nvdisasm's ???n for reserved values:
                    # the names are shown, the register is the value
                    rf, vname = reg, self.fld(lo, hi, "r" + reg.lower())
                    if vname not in self._attached:
                        self._attached[vname] = rf
                        self.attach.append(
                            f"attach variables [ {vname} ] [ {' '.join(REGFILES[rf][0])} ];"
                        )
                    t = self.table(
                        f"wrapv{fname}",
                        [f"@T@: {fname} is {fname} & {vname} {{ export {vname}; }}"],
                    )
                    (self._ureg_tables if rf == "UR" else self._reg_tables).add(t)
                    if rf in ("P", "UP"):
                        self._pred_tables.add(t)
                    return t
                if n == 4 and all(s == f"B{v}" for v, s in render.items()):
                    # convergence barriers: B0..B7 are the language's barrier
                    # registers, B8..B15 have none and are their number
                    raw, top = self.fld(lo, hi), self.fld(hi, hi)
                    bv = self.fld(lo, lo + 2, "rb")
                    if bv not in self._attached:
                        self._attached[bv] = "B"
                        bregs = " ".join(f"B{i}" for i in range(8))
                        self.attach.append(f"attach variables [ {bv} ] [ {bregs} ];")
                    t = self.table(
                        f"wrapb{fname}",
                        [
                            f"@T@: {fname} is {fname} & {top}=0 & {bv} {{ export {bv}; }}",
                            f"@T@: {fname} is {fname} & {top}=1 & {raw} "
                            f"{{ export *[const]:1 {raw}; }}",
                        ],
                    )
                    self._num_tables.add(t)
                    return t
                t = self.table(f"wrap{fname}", [f"@T@: {fname} is {fname} {{ }}"])
                self._note_group(t, g.bits, render)
                return t
        # general: one constructor per value
        lines = []
        for v, s in sorted(render.items()):
            cons = " & ".join(self.value_constraint(g.bits, v))
            disp = q(s) if s else ""
            lines.append(f"@T@: {disp} is {cons} {{ }}")
        t = self.table(f"seg{g.bits}{si}", lines)
        self._note_group(t, g.bits, render)
        return t

    @staticmethod
    def _reserved_regfile(render: dict[int, str], n: int) -> str | None:
        """The register file a name list shows, apart from values nvdisasm
        prints as ???<value>."""
        for rf, (names, nb) in REGFILES.items():
            if nb != n:
                continue
            if any(s == f"???{v}" for v, s in render.items()) and all(
                s == names[v] or s == f"???{v}" for v, s in render.items()
            ):
                return rf
        return None

    def _note_group(self, t: str, bits: list[int], render: dict[int, str]) -> None:
        self._namelist[t] = (list(bits), dict(render))
        if set(render.values()) <= {"", ".reuse"} or all(
            re.fullmatch(r"(\?PM\d)?", s) for s in render.values()
        ):
            # an operand-reuse hint, or the ?PM scheduling hint nvdisasm
            # prints after the last operand, changes no value
            self._display_only.add(t)

    def numeric_table(self, g: M.Group) -> str:
        r = g.numeric
        rs = ranges_of(g.bits)
        parts, shift, fl = [], 0, []
        for lo, hi in rs:
            top = (lo, hi) == rs[-1]
            f = self.fld(lo, hi, "s" if (top and r["signed"]) else "")
            fl.append(f)
            parts.append(f"({f} << {shift})" if shift else f)
            shift += hi - lo + 1
        expr = " | ".join(parts) if len(parts) > 1 else parts[0]
        if len(parts) > 1 and r["signed"]:
            expr = (
                parts[-1].replace(fl[-1], fl[-1]) if False else expr
            )  # top part signed carries the sign
        scale = r["scale"]
        val = f"({expr}) * {scale}" if scale != 1 else f"{expr} + 0"
        if r.get("float"):
            # SLEIGH cannot print floating point: show the IEEE bit pattern
            val = f"({expr}) << {r['shift']}"
        if r.get("pcrel"):
            val = f"inst_start + {r.get('bias', 0)} + {val}"
        pat = " & ".join(fl)
        sz = 4
        if r.get("pcrel"):
            inner = self.table(
                f"numv{g.bits}{r}",
                [f"@T@: val is {pat} [ val = {val}; ] {{ export *:8 val; }}"],
            )
            self._target_tables.add(inner)
        else:
            wide = len(g.bits) + max(r.get("scale", 1), 1).bit_length() - 1
            sz = (
                8
                if (
                    (r.get("float") and r["shift"] + len(g.bits) > 32)
                    or (not r.get("float") and wide > 31)
                )
                else 4
            )
            inner = self.table(
                f"numv{g.bits}{r}",
                [f"@T@: val is {pat} [ val = {val}; ] {{ export *[const]:{sz} val; }}"],
            )
        lines = []
        plus = r.get("plus")
        zero = r.get("zero_empty")
        if zero:
            zc = " & ".join(f"{f}=0" for f in fl)
            lines.append(f"@T@: is {zc} {{ export 0:{8 if r.get('pcrel') else sz}; }}")
        elif r.get("zero_text") is not None:
            # a zero printed as text of its own ([RZ] for a zero offset)
            zc = " & ".join(f"{f}=0" for f in fl)
            zt = q(r["zero_text"]) if r["zero_text"] else ""
            lines.append(f"@T@: {zt} is {zc} {{ export 0:{sz}; }}")
        fsh = r["shift"] if r.get("float") else 0
        for v, text in sorted(r.get("special", {}).items()):
            # a value with a spelling of its own (R2P's 0xffff, printed as nothing)
            vc = " & ".join(self.value_constraint(g.bits, v))
            lines.append(
                f"@T@: {q(text) if text else ''} is {vc} {{ export {v << fsh:#x}:{sz}; }}"
            )
        # a printed prefix (the ", " of an optional operand) goes before the value
        pre = f'{q(r["prefix"])}^' if r.get("prefix") else ""
        if plus == 2 or (plus == 1 and not r["signed"]):
            lines.append(f'@T@: {pre}"+"^{inner} is {inner} {{ export {inner}; }}')
        elif plus == 1:
            hi = rs[-1][1]
            sg = f"{self.prefix}f_{hi}_{hi}_sgn"
            self.fields[sg] = f"    {sg} = ({hi},{hi})"
            lines.append(
                f'@T@: {pre}"+"^{inner} is {inner} & {sg}=0 {{ export {inner}; }}'
            )
            lines.append(f"@T@: {pre}{inner} is {inner} & {sg}=1 {{ export {inner}; }}")
        elif (
            len(rs) == 1
            and rs[0][0] % 4 == 0
            and not r.get("pcrel")
            and r["scale"] == 1
            and (
                (len(g.bits) == 64 and not r["signed"] and not r.get("float"))
                or (
                    r.get("float")
                    and r["shift"] % 4 == 0
                    and len(g.bits) % 4 == 0
                    and r["shift"] + len(g.bits) == 64
                )
            )
        ):
            # SLEIGH shows a 64-bit constant as a signed number; nvdisasm shows
            # it unsigned (or, for a double, as its bit pattern here).  With the
            # top bit set, print it digit by digit.
            lo, hi = rs[0]
            sg = f"{self.prefix}f_{hi}_{hi}_sgn"
            self.fields[sg] = f"    {sg} = ({hi},{hi})"
            digits = []
            for k in range(len(g.bits) // 4 - 1, -1, -1):
                fname = self.fld(lo + 4 * k, lo + 4 * k + 3, "hex")
                if fname not in self._attached:
                    self._attached[fname] = "names"
                    names = " ".join(q(f"{v:x}") for v in range(16))
                    self.attach.append(f"attach names [ {fname} ] [ {names} ];")
                digits.append(fname)
            zeros = "0" * (r.get("shift", 0) // 4) if r.get("float") else ""
            tail = f'^"{zeros}"' if zeros else ""
            lines.append(f"@T@: {pre}{inner} is {inner} & {sg}=0 {{ export {inner}; }}")
            lines.append(
                f'@T@: {pre}"0x"^{"^".join(digits)}{tail} is {inner} & {sg}=1 & '
                f'{" & ".join(digits)} {{ export {inner}; }}'
            )
        else:
            lines.append(f"@T@: {pre}{inner} is {inner} {{ export {inner}; }}")
        t = self.table(f"num{g.bits}{r}", lines)
        if not r.get("pcrel") and sz == 8:
            self._wide.add(t)  # a 64-bit value (a double's bit pattern)
        if r.get("pcrel"):
            self._target_tables.add(t)
        elif not (sz == 8 and not r.get("float")):
            # 64-bit integer immediates (BMOV.64, CALL.ABS, ...) are display and
            # data-flow only: arithmetic templates and address bodies are 32-bit
            self._num_tables.add(t)
        elif wide <= 32:
            # a 32-bit immediate exported as 8 bytes only so it displays
            # unsigned: a plain immediate operand still exports its low 4 bytes
            self._num8.add(t)
        return t

    # ---- constructors --------------------------------------------------
    def _comma_parts(self, g: M.Group, si: int, a0, lo: int, hi: int):
        """(lo, hi, table) per operand when segment si of g spans a
        top-level comma of the seed text, else None."""
        if g.numeric is not None or getattr(g, "literal", False) or not g.values:
            return None
        cuts, depth = [], 0
        for k in range(lo, hi):
            if a0[k] in ("[", "(", "{"):
                depth += 1
            elif a0[k] in ("]", ")", "}"):
                depth -= 1
            elif a0[k] == "," and depth == 0:
                cuts.append(k)
        if not cuts:
            return None
        texts = {v: segs[si].split(",") for v, segs in g.values.items()}
        if any(len(t) != len(cuts) + 1 for t in texts.values()):
            return None
        bounds = [lo] + [c + 1 for c in cuts]
        ends = cuts + [hi]
        out = []
        for k, (plo, phi) in enumerate(zip(bounds, ends)):
            lines = []
            for v, t in sorted(texts.items()):
                cons = " & ".join(self.value_constraint(g.bits, v))
                part = t[k].strip()
                lines.append(f"@T@: {q(part) if part else ''} is {cons} {{ }}")
            t_ = self.table(f"cpart{g.bits}{si}{k}", lines)
            self._note_group(t_, g.bits, {v: t[k].strip() for v, t in texts.items()})
            out.append((plo, phi, t_))
        return out

    def _expand(self, m: M.Model, gi: int, tag: str) -> None:
        """One form per value of group gi, its text made literal."""
        g = m.groups[gi]
        for v, segs in sorted(g.values.items()):
            m2 = _copy.copy(m)
            m2.fixed = dict(m.fixed)
            m2.fixed.update({b: (v >> k) & 1 for k, b in enumerate(g.bits)})
            lit = M.Group(bits=[])
            lit.values = {0: list(segs)}
            lit.segments = list(g.segments)
            lit.literal = True  # type: ignore[attr-defined]
            lit.slot = getattr(g, "slot", 0)  # type: ignore[attr-defined]
            m2.groups = m.groups[:gi] + [lit] + m.groups[gi + 1 :]
            self.form(m2, f"{tag}[{v}]")

    def form(self, m: M.Model, tag: str) -> None:
        # a group that drives the base mnemonic (atom 0) cannot be a sub-table:
        # Ghidra needs literal mnemonic text.  Expand it into one form per value.
        # So is a group whose values the hand-written semantics tell apart.
        for gi, g in enumerate(m.groups):
            if (
                g.numeric is None
                and not getattr(g, "literal", False)
                and g.bits
                and (
                    any(lo == 0 for lo, _ in g.segments)
                    or (self.split.get(tag) == tuple(g.bits) and _splittable(g))
                    or (
                        g.segments
                        and min(lo for lo, _ in g.segments) < _n_mn(m)
                        and SEM.split_group(_base(m), g.values, m.arch)
                    )
                )
            ):
                self._expand(m, gi, tag)
                return
        # (64-bit words) an operand nvdisasm omits for one value (zero, or a
        # default such as R2P's 0xffff): a form with that value pinned and no
        # operand, and a form that always prints it, so Ghidra's operand
        # count matches
        for gi, g in enumerate(m.groups if self.ctrl_slot else []):
            r = g.numeric
            if r is None or len(g.segments) != 1 or r.get("float") or r.get("pcrel"):
                continue
            empty = [v for v, t in r.get("special", {}).items() if t == ""]
            if r.get("zero_empty") and 0 not in empty:
                empty.append(0)
            if not empty:
                continue
            lo, hi = g.segments[0]
            nmn = _n_mn(m)
            whole = (
                lo == nmn or (lo > 0 and m.skel[lo - 1] == ",") or r.get("prefix")
            ) and (hi == len(m.skel) or m.skel[hi] == ",")
            if not whole or lo < nmn:
                continue
            for v in empty:
                m2 = _copy.copy(m)
                m2.fixed = dict(m.fixed)
                m2.fixed.update({b: (v >> k) & 1 for k, b in enumerate(g.bits)})
                gone = M.Group(bits=[])  # prints nothing in place of the seed's text
                gone.values = {0: [""]}
                gone.segments = list(g.segments)
                gone.literal = True  # type: ignore[attr-defined]
                m2.groups = m.groups[:gi] + [gone] + m.groups[gi + 1 :]
                self.form(m2, f"{tag}[-{gi}.{v}]")
            g2 = _copy.copy(g)
            r2 = dict(r)
            r2["zero_empty"] = False
            r2.pop("zero_text", None)
            r2["special"] = {v: t for v, t in r.get("special", {}).items() if t}
            pre = r2.pop("prefix", "")
            g2.numeric = r2
            m3 = _copy.copy(m)
            extra = []
            if pre:
                comma = M.Group(bits=[])
                comma.values = {0: [pre]}
                comma.segments = list(g.segments)
                comma.literal = True  # type: ignore[attr-defined]
                comma.slot = getattr(g, "slot", 0) - 1  # type: ignore[attr-defined]
                extra = [comma]
            m3.groups = m.groups[:gi] + extra + [g2] + m.groups[gi + 1 :]
            self.form(m3, f"{tag}[+{gi}]")
            return
        # optional operands: a group printing ", X" for some values and nothing
        # for others becomes two forms, so the operand is a real operand
        for gi, g in enumerate(m.groups):
            if (
                g.numeric is not None
                or getattr(g, "literal", False)
                or len(g.segments) != 1
                or not g.values
            ):
                continue
            lo_ = g.segments[0][0]
            if self.ctrl_slot and m.skel[:lo_].count("{") > m.skel[:lo_].count("}"):
                continue  # a member of a {...} list, not an optional operand
            texts = {v: t[0] for v, t in g.values.items()}
            lead = all((not t) or t.startswith(",") for t in texts.values())
            trail = all((not t) or t.endswith(",") for t in texts.values())
            withc = {v: t for v, t in texts.items() if t}
            if not withc or len(withc) == len(texts) or not (lead or trail):
                continue
            empty = [v for v, t in texts.items() if t == ""]
            # one form per sub-cube of the values that print nothing, not per
            # value: a wide group would otherwise give thousands of forms
            for cube in _cubes(set(empty), len(g.bits)):
                m2 = _copy.copy(m)
                m2.fixed = dict(m.fixed)
                m2.fixed.update({g.bits[k]: v for k, v in cube.items()})
                # the group's text goes too: a seed that printed the operand
                # keeps it in its skeleton, which would show as literal text
                gone = M.Group(bits=[])
                gone.values = {0: [""]}
                gone.segments = list(g.segments)
                gone.literal = True  # type: ignore[attr-defined]
                gone.slot = getattr(g, "slot", 0)  # type: ignore[attr-defined]
                m2.groups = m.groups[:gi] + [gone] + m.groups[gi + 1 :]
                self.form(m2, f"{tag}[-{gi}]")
            m3 = _copy.copy(m)
            comma = M.Group(bits=[])
            comma.values = {0: [","]}
            comma.segments = list(g.segments)
            comma.literal = True  # type: ignore[attr-defined]
            comma.slot = getattr(g, "slot", 0) + (-1 if lead else 1)  # type: ignore[attr-defined]
            g2 = _copy.copy(g)
            g2.values = {v: [t[1:] if lead else t[:-1]] for v, t in withc.items()}
            g2.rejected = set(range(1 << len(g.bits))) - set(g2.values)
            m3.groups = m.groups[:gi] + [comma, g2] + m.groups[gi + 1 :]
            self.form(m3, f"{tag}[+{gi}]")
            return
        a0 = m.skel
        first_space = m.text.find(" ")
        # atom index where operands begin
        pos, n_mn = 0, len(a0)
        for i, at in enumerate(a0):
            k = m.text.find(at, pos)
            if first_space >= 0 and k > first_space:
                n_mn = i
                break
            pos = k + len(at)
        repl = []  # (lo, hi, symbol or None, is_mnemonic)
        syms = []
        for g in m.groups:
            for si, (lo, hi) in enumerate(g.segments):
                parts = (
                    self._comma_parts(g, si, a0, lo, hi) if self.ctrl_slot else None
                )
                if parts:
                    # (64-bit words) one segment that prints several operands
                    # ("RZ, R96"): a sub-table per operand, so Ghidra counts
                    # them apart
                    for plo, phi, t in parts:
                        repl.append((plo, phi, t, False, getattr(g, "slot", 0)))
                        syms.append(t)
                    continue
                sym = self.segment_symbol(g, si)
                if sym is None:
                    continue
                if lo < n_mn or (
                    lo == hi == n_mn
                    and all(
                        (segs[si] if g.numeric is None else ".").startswith(".")
                        or not segs[si]
                        for segs in (
                            g.values.values() if g.numeric is None else [["."]]
                        )
                    )
                ):
                    in_mn = True
                else:
                    in_mn = False
                if sym.startswith("LIT:"):
                    repl.append(
                        (
                            lo,
                            hi,
                            q(sym[4:]) if sym[4:] else None,
                            in_mn,
                            getattr(g, "slot", 0),
                        )
                    )
                    continue
                if sym in syms:  # SLEIGH forbids naming one operand twice
                    orig = sym
                    valued = self._valued_table(orig)
                    body = f"export {orig};" if valued else ""
                    sym = self.table(
                        f"alias{sym}{syms.count(sym)}{body}",
                        [f"@T@: {orig} is {orig} {{ {body} }}"],
                    )
                    for st in (
                        self._reg_tables,
                        self._ureg_tables,
                        self._num_tables,
                        self._pred_tables,
                    ):
                        if orig in st:
                            st.add(sym)
                    if orig in self._reg_field:
                        self._reg_field[sym] = self._reg_field[orig]
                repl.append((lo, hi, sym, in_mn, getattr(g, "slot", 0)))
                syms.append(sym)
        repl.sort(key=lambda r: (r[0], r[1], r[4]))
        mn, ops = [], []
        posi = 0

        def lit(i, j, into):
            for k in range(i, j):
                into.append(q(a0[k]))

        for lo, hi, sym, in_mn, _slot in repl:
            # constant atoms before this segment
            for k in range(posi, lo):
                (mn if k < n_mn else ops).append(q(a0[k]))
            if sym is not None:
                (mn if in_mn else ops).append(sym)
            posi = max(posi, hi)
        for k in range(posi, len(a0)):
            (mn if k < n_mn else ops).append(q(a0[k]))
        disp = "^".join(mn)
        optabs = []
        if ops:
            optabs = self.operand_tables(ops, syms, family(a0[0] if a0 else ""))
            disp += " " + ",".join(optabs)
        mn_syms = [x for x in mn if not x.startswith('"')]
        syms = mn_syms + optabs
        pins = dict(m.fixed)
        # a group that prints nothing still accepts only its values (a
        # reserved value left out of it must not match): pin each bit all its
        # values agree on, since no sub-table carries the constraint
        for g in m.groups:
            if (
                g.numeric is None
                and g.values
                and not g.segments
                and not getattr(g, "literal", False)
            ):
                for k, b in enumerate(g.bits):
                    vals = {(v >> k) & 1 for v in g.values}
                    if len(vals) == 1 and b not in pins:
                        pins[b] = vals.pop()
        cons = ["pred_exec"] + self.constraint(pins) + sorted(set(syms))
        eff = dict(pins)
        for g in m.groups:
            if (
                g.numeric is None
                and len(g.values) == 1
                and g.bits
                and not getattr(g, "literal", False)
            ):
                (v,) = g.values
                eff.update({b: (v >> k) & 1 for k, b in enumerate(g.bits)})
        if self.ctrl_slot and all(eff.get(b_) == 0 for b_ in range(60, 64)):
            # top four bits zero: a control word unless it sits in an
            # instruction slot (sass_pascal_base.sinc, islot)
            cons.append("islot=1")
        # the groups' value sets are part of the pattern too: two forms with
        # the same fixed bits but different accepted values are different
        key = " & ".join(sorted(self.constraint(eff))) + repr(
            sorted(
                (tuple(g.bits), tuple(sorted(g.values)))
                for g in m.groups
                if g.numeric is None and not getattr(g, "literal", False) and g.bits
            )
        )
        seen = self.__dict__.setdefault("_patterns", {})
        base = a0[0] if a0 else ""
        mods = [
            t
            for it in mn
            if it.startswith('"')
            for t in it[1:-1].split(".")
            if t and t != base
        ]
        variable = bool(mn_syms)
        if SEM.memory(base):
            # cache, scope and eviction hints leave a single thread's value
            # alone; only a width or sign does not (and is expanded above)
            n_mn = _n_mn(m)
            variable = any(
                SEM.width_group(g.values)
                for g in m.groups
                if g.numeric is None
                and not getattr(g, "literal", False)
                and g.bits
                and g.segments
                and min(lo for lo, _ in g.segments) < n_mn
            )
        sem = SEM.body(
            base,
            mods,
            [(t, self.opkind.get(t, "other")) for t in optabs],
            self.pcodeops,
            variable_mods=variable,
            reg_fields={t: self._op_field[t] for t in optabs if t in self._op_field},
            sel=self.selectors(m, mods),
            arch=m.arch,
        )
        # a raw field a modifier selector tests is part of the pattern
        for f in dict.fromkeys(re.findall(r"\b(pf_\d+_\d+)\b", sem)):
            if f not in cons:
                cons.append(f)
        # a raw register field the body indexes the register file with is
        # part of the pattern
        for f in dict.fromkeys(
            self._op_field[t] for t in optabs if t in self._op_field
        ):
            if re.search(rf"\b{f}\b", sem) and f not in cons:
                cons.append(f)
        override = self.sem_override.get(tag)
        if SEM.LAST_SELECTED[0] and tag in self.generic:
            # a template the p-code check rejected (it differs from the
            # hand-written body where the A100 has not confirmed it)
            self.trusted.discard(tag)
            override = None
            sem = SEM.generic(
                base, [(t, self.opkind.get(t, "other")) for t in optabs], self.pcodeops
            )
        elif SEM.LAST_SELECTED[0]:
            # a GPU-checked template: no hand-written body replaces it
            self.trusted.add(tag)
            override = None
        elif override is None and tag in self.generic:
            # measured to differ from the hand-written p-code on some word
            sem = SEM.generic(
                base, [(t, self.opkind.get(t, "other")) for t in optabs], self.pcodeops
            )
        if override is not None:
            tb, extra = override
            sem = tb.replace("build pred_exec;", "")
            cons = cons + [x for x in extra if x not in cons]
        # a body that writes an operand after the first (the register of
        # ATOMG.CAS P1, R8, ...) needs that operand's register, not the
        # constant 0 a source operand at RZ reads as.  A body transplanted
        # in an earlier round may already name the register table.
        if len(optabs) > 1 and "=" in sem:
            fam = family(a0[0] if a0 else "")
            before = set(self.tables)
            twin = self.operand_tables(
                ops, syms, fam, nozero=set(range(1, len(optabs)))
            )
            dst = {
                i
                for i in range(1, len(optabs))
                if re.search(rf"\b({optabs[i]}|{twin[i]})\s*=(?!=)", sem)
            }
            if dst:
                new = self.operand_tables(ops, syms, fam, nozero=dst)
                ren = {a: b for a, b in zip(optabs, new) if a != b}
                if ren:
                    sem = re.sub(
                        r"\b(" + "|".join(map(re.escape, ren)) + r")\b",
                        lambda mm: ren[mm.group(1)],
                        sem,
                    )
                    cons = [ren.get(x, x) for x in cons]
                    disp = disp.replace(" " + ",".join(optabs), " " + ",".join(new), 1)
                    optabs = new
            for t in set(self.tables) - before - set(optabs):
                del self.tables[t]  # a twin no constructor uses
        if tag in self.skip or f":{disp} is {' & '.join(cons)}" in self.skip:
            return
        line = f"# {tag}: {m.text}\n:{disp} is {' & '.join(cons)} {{ build pred_exec; {sem} }}\n"
        if key in seen:
            idx, odisp, om = seen[key]
            if odisp != disp:
                self.__dict__.setdefault("dup_conflicts", []).append(
                    (tag, m.text, om.text)
                )
                if score(m) > score(om):
                    self.ctors[idx] = line
                    seen[key] = (idx, disp, m)
            return
        seen[key] = (len(self.ctors), disp, m)
        self.ctors.append(line)
        self.tags.append(tag)
        self.models[tag] = m
        for k, ex in enumerate(self.extras.get(tag, [])):
            if f"{tag}!{k}" in self.skip:
                continue
            more = self.constraint({b: v for b, v in ex.items() if b not in pins})
            if more and f":{disp} is {' & '.join(cons + more)}" not in self.skip:
                self.ctors.append(
                    f"# {tag}!{k}: {m.text}\n:{disp} is {' & '.join(cons + more)}"
                    f" {{ build pred_exec; {sem} }}\n"
                )
        # where a hand-written root decodes some of this form's words with
        # its own semantics: a copy restricted to that root's pattern, with
        # the root's body over its own (hidden) operands
        own = set()
        # a GPU-checked template keeps all its words: no hand-written copy
        mine = [] if tag in self.trusted else self.hwcopies.get(tag, [])
        for k, (hpat, hbody, hbits) in enumerate(mine):
            own.add((hpat, tuple(sorted(hbits.items()))))
            more = self.constraint({b: v for b, v in hbits.items() if b not in pins})
            head = f":{disp} is {' & '.join(cons + more)} & {hpat}"
            if head in self.skip or f"{tag}@{k}" in self.skip:
                continue
            self.ctors.append(
                f"# {tag}@{k}: {m.text}\n{head} {{ build pred_exec; {hbody} }}\n"
            )
        # an ancestor's copy is more specific than the ancestor but not than
        # this form, and would take this form's words: a copy of this form on
        # the same pattern, with this form's own body, keeps it the more
        # specific (tagged <form>%<ancestor>@<k>)
        anc = [tag[:i] for i, ch in enumerate(tag) if ch in ".[" and i]
        for a in anc:
            for k, (hpat, _hbody, hbits) in enumerate(self.hwcopies.get(a, [])):
                key = (hpat, tuple(sorted(hbits.items())))
                if key in own:
                    continue  # this form's own copy, or a nearer ancestor's
                own.add(key)
                more = self.constraint(
                    {b: v for b, v in hbits.items() if b not in pins}
                )
                # SLEIGH forbids naming one operand twice: the root's
                # operands this form already carries are left out of it
                terms = [x.strip() for x in hpat.strip()[1:-1].split("&")]
                if any(c in x for x in terms for c in "()|"):
                    continue
                pat = " & ".join(x for x in terms if x not in cons)
                if not pat:
                    continue
                head = f":{disp} is {' & '.join(cons + more)} & ({pat})"
                if head in self.skip:
                    continue
                self.ctors.append(
                    f"# {tag}%{a}@{k}: {m.text}\n{head} {{ build pred_exec; {sem} }}\n"
                )
        # likewise an ancestor's overlap copy (<ancestor>!<k>), made to win an
        # overlap with some other form, would take this form's words (the
        # IMAD.MOV and IMAD.SHL aliases of IMAD): the same restriction on this
        # form keeps it the more specific
        eff = None
        for a in anc:
            for k, ex in enumerate(self.extras.get(a, [])):
                if f"{a}!{k}" in self.skip or f"{tag}%{a}!{k}" in self.skip:
                    continue
                if eff is None:
                    eff = Emitter.effective(m)
                if any(eff.get(b, v) != v for b, v in ex.items()):
                    continue  # the copy cannot take this form's words
                more = self.constraint(
                    {b: v for b, v in ex.items() if b not in pins and b not in eff}
                )
                if not more:
                    continue
                head = f":{disp} is {' & '.join(cons + more)}"
                if head in self.skip:
                    continue
                self.ctors.append(
                    f"# {tag}%{a}!{k}: {m.text}\n{head} {{ build pred_exec; {sem} }}\n"
                )
        self.optabs_of[tag] = optabs
        import random as _r

        # str hash() is salted per process: seed from a stable checksum so
        # every build draws the same sample words for a form
        rng = _r.Random(zlib.crc32(tag.encode()) & 0xFFFF)
        ws = []
        for a in M._assigns(m, 6, rng):
            w = m.word_for(a)
            for b_, v_ in m.fixed.items():
                w = (w & ~(1 << b_)) | (v_ << b_)
            ws.append(w)
        self.samples[tag] = ws
        return
        self.ctors.append(
            f"# {tag}: {m.text}\n:{disp} is {' & '.join(cons)} {{ build pred_exec; }}\n"
        )

    LIT_REGS = {"RZ", "URZ", "PT", "UPT"}
    # register names the base grammar defines, so a literal operand naming one
    # (a group split into one form per value) exports it as a value
    LIT_REG_RE = re.compile(
        r"^(R([0-9]|[1-9][0-9]|1[0-9][0-9]|2[0-4][0-9]|25[0-4])"
        r"|UR([0-9]|[1-5][0-9]|6[0-2])|U?P[0-6]|B[0-7])$"
    )

    def is_lit_reg(self, lit: str) -> bool:
        return lit in self.LIT_REGS or bool(self.LIT_REG_RE.match(lit))

    PREFIX = {"", "-", "|", "-|", "!", "~"}

    def _operand_spec(self, op, op_syms, core, shape, fam):
        """[(extra constraint, body)], extra pattern symbols.  A modifier
        group in front of the value (one printing "-" for some words and
        nothing for others) becomes one constructor per value, each
        exporting the value that word means."""
        groups = [
            x for x in op_syms if x in self._namelist and x not in self._display_only
        ]
        plain = [x for x in op_syms if x not in groups]
        if not groups:
            body, extra = self._operand_value(plain, core, shape, fam)
            return [("", body)], extra
        first = next((i for i, it in enumerate(op) if self._valued_table(it)), None)
        if first is None:
            # a literal register (-RZ) is the value
            first = next(
                (
                    i
                    for i, it in enumerate(op)
                    if it.startswith('"') and self.is_lit_reg(it[1:-1])
                ),
                None,
            )
        if first is None:
            return [("", "")], []
        pre = [x for x in groups if op.index(x) < first]
        post = [x for x in groups if op.index(x) > first]
        if any(
            not set(self._namelist[x][1].values()) <= {"", "|", ".reuse", "|.reuse"}
            for x in post
        ):
            return [("", "")], []
        if any(not set(self._namelist[x][1].values()) <= self.PREFIX for x in pre):
            return [("", "")], []
        body, extra = self._operand_value(plain, core, shape, fam)
        mm = re.match(r"^(.*?)export (.+);$", body)
        if not body or not mm or not pre:
            return [("", body if not pre else "")], extra
        stmts, val = mm.group(1), mm.group(2)
        if not re.match(r"^\w+$", val):
            val = f"({val})"
        pred = any(x in self._pred_tables for x in plain)
        import itertools

        out = []
        for combo in itertools.product(
            *[sorted(self._namelist[x][1].items()) for x in pre]
        ):
            txt = "".join(sv for _, sv in combo)
            cons = " & ".join(
                c
                for x, (v, _) in zip(pre, combo)
                for c in self.value_constraint(self._namelist[x][0], v)
            )
            if txt == "":
                out.append((cons, body))
                continue
            if pred and txt == "!":
                e, sz = f"!{val}", 1
            elif not pred and fam == "f" and txt in ("-", "|", "-|"):
                e = {"-": f"f- {val}", "|": f"abs({val})", "-|": f"f- abs({val})"}[txt]
                sz = 8 if any(x in self._wide for x in plain) else 4
            elif not pred and fam == "i" and txt in ("-", "~"):
                e = f"-{val}" if txt == "-" else f"~{val}"
                sz = 8 if any(x in self._wide for x in plain) else 4
            else:
                return [("", "")], []
            out.append((cons, f"{stmts}local nv:{sz} = {e}; export nv;"))
        return out, extra

    ADDR_RE = re.compile(r"^\[([RU])(\.64)?(?:\.X(4|8|16))?(\+?U)?(\+?N)?\]$")

    def _operand_value(self, op_syms, core, shape, fam):  # noqa: C901
        """The p-code value an operand table exports, and any extra pattern
        symbols that needs; ('', []) when the printed operand says more than
        the exported value would (a modifier group, a negation the family
        does not define, an address part not understood)."""
        if shape == "N" and len(op_syms) == 1 and op_syms[0] in self._num8:
            return f"local nv:4 = {op_syms[0]}:4; export nv;", []
        if any(
            not self._valued_table(x) and x not in self._display_only for x in op_syms
        ):
            return "", []  # a group inside the operand changes its meaning
        regs = [x for x in core if self._is_reg_table(x)]
        nums = [x for x in core if x in self._num_tables]
        if shape.endswith("c[N][N]") or shape.endswith("c[N][N]|"):
            if shape not in ("c[N][N]",):
                return "", []
            b_, o_ = nums[:2]
            return f"local ca:4 = ({b_} << 16) + {o_}; export *[constmem]:4 ca;", []
        if shape == "cx[U][N]":
            u_, o_ = regs[0], nums[0]
            return (
                f"local ca:4 = (zext({u_}) << 16) + {o_}; export *[constmem]:4 ca;",
                [],
            )
        md = re.match(r"^desc\[U\](\[.*\])$", shape)
        if md:
            # desc[URx][Ra.64+off]: the uniform register holds the access
            # policy, not part of the address, which is the register pair
            # plus the offset (as the hand-written grammar reads it)
            shape = md.group(1)
            regs = [x for x in regs if x not in self._ureg_tables]
        m = self.ADDR_RE.match(shape)
        if m:
            kind0, pair, scale, ur, num = m.groups()
            r_ = regs[0]
            extra = []
            if pair:
                if kind0 != "R" or r_ not in self._reg_field:
                    return "", []
                lo_, hi_ = self._reg_field[r_]
                raw = self.fld(lo_, hi_)
                extra.append(raw)
                e = (
                    f"local rr:1 = {raw}; local ro:4 = zext(rr) * 4; "
                    "local ea:8 = *[register]:8 ro;"
                )
                if scale:
                    e += f" ea = ea << {(4, 8, 16).index(int(scale)) + 2};"
                if ur:
                    e += f" ea = ea + zext({regs[1]});"
                if num:
                    e += f" ea = ea + sext({nums[0]});"
                return e + " export ea;", extra
            if not (scale or ur or num):
                return f"export {r_};", []
            e = f"local ea:4 = {r_};"
            if scale:
                e += f" ea = ea << {(4, 8, 16).index(int(scale)) + 2};"
            if ur:
                e += f" ea = ea + {regs[1]};"
            if num:
                e += f" ea = ea + {nums[0]};"
            return e + " export ea;", []
        if shape == "[N]":
            return f"export {nums[0]};", []
        lit = shape.replace(".reuse", "")
        if not regs and not nums and self.is_lit_reg(lit):
            return f"export {lit};", []  # a literal register and a reuse hint
        if shape.startswith("["):
            return "", []
        if len(regs) == 1 and not nums:
            r_ = regs[0]
            sh = shape.replace(".reuse", "")
            if sh in ("R", "U"):
                return f"export {r_};", []
            pred = r_ in self._pred_tables
            if pred and sh == "!R":
                return f"local nv:1 = !{r_}; export nv;", []
            if fam == "f" and sh == "-R":
                return f"local nv:4 = f- {r_}; export nv;", []
            if fam == "f" and sh == "|R|":
                return f"local nv:4 = abs({r_}); export nv;", []
            if fam == "f" and sh == "-|R|":
                return f"local nv:4 = f- abs({r_}); export nv;", []
            if fam == "i" and sh in ("-R", "-U"):
                return f"local nv:4 = -{r_}; export nv;", []
            if fam == "i" and sh in ("~R", "~U"):
                return f"local nv:4 = ~{r_}; export nv;", []
            return "", []
        if len(nums) == 1 and not regs and shape == "N":
            return f"export {nums[0]};", []
        nsz = 8 if nums and nums[0] in self._wide else 4
        if fam == "f" and len(nums) == 1 and not regs and shape == "-N":
            return f"local nv:{nsz} = f- {nums[0]}; export nv;", []
        if fam == "i" and len(nums) == 1 and not regs and shape == "-N":
            return f"local nv:{nsz} = -{nums[0]}; export nv;", []
        return "", []

    def _valued_table(self, t: str) -> bool:
        return (
            t in self._reg_tables
            or t in self._ureg_tables
            or t in self._num_tables
            or t in self._pred_tables
        )

    def operand_tables(
        self, items: list[str], syms: list[str], fam: str = "", nozero=frozenset()
    ) -> list[str]:
        """Group display items into comma-separated operands; each operand
        becomes exactly one sub-table, so Ghidra's operand list matches the
        operands nvdisasm prints."""
        opers, cur, depth = [], [], 0
        for it in items:
            # (64-bit words) a comma inside {...}, [...] or (...) separates no
            # operands
            if self.ctrl_slot and it in (q("{"), q("["), q("(")):
                depth += 1
            elif self.ctrl_slot and it in (q("}"), q("]"), q(")")):
                depth -= 1
            if it == q(",") and depth <= 0:
                opers.append(cur)
                cur = []
            else:
                cur.append(it)
        opers.append(cur)
        out = []
        for oi, op in enumerate(opers):
            dst = oi == 0 or oi in nozero  # written, not only read
            if not dst:
                op = [self._zero.get(it, it) for it in op]
            op_syms = [it for it in op if not it.startswith('"')]
            disp = "^".join(op) if op else '""'
            if op_syms:
                pat = " & ".join(dict.fromkeys(op_syms))
                regs = [x for x in op_syms if self._is_reg_table(x)]
                nums = [x for x in op_syms if x in self._num_tables or x in self._num8]
                core = [
                    it
                    for it in op
                    if it.startswith('"')
                    or it in self._reg_tables
                    or it in self._num_tables
                    or it in self._num8
                    or it in self._ureg_tables
                ]
                shape = "".join(
                    (
                        it[1:-1]
                        if it.startswith('"')
                        else (
                            "R"
                            if it in self._reg_tables
                            else ("U" if it in self._ureg_tables else "N")
                        )
                    )
                    for it in core
                )
                spec, extra = self._operand_spec(op, op_syms, core, shape, fam)
                if extra:
                    op_syms = op_syms + extra
                    pat = " & ".join(dict.fromkeys(op_syms))
                body = spec[0][1]
                tg = [x for x in op_syms if x in self._target_tables]
                # a target printed with display-only parts (a trailing mode
                # name) still exports the target, so calls and branches flow
                rest = [x for x in op_syms if x not in tg]
                if len(tg) == 1 and not any(
                    x in self._reg_tables
                    or x in self._ureg_tables
                    or x in self._num_tables
                    or x in self._target_tables
                    for x in rest
                ):
                    body = f"export {tg[0]};"
                    spec = [("", body)]
                lit_reg = re.match(r"^export (\w+);$", body)
                if not body:
                    kind = "other"
                elif lit_reg and self.is_lit_reg(lit_reg.group(1)):
                    kind = "reg" if dst else "lit"
                elif "local nv" in body:
                    kind = "regsrc"
                elif "constmem" in body:
                    kind = "cbuf"
                elif "local ea:8" in body:
                    kind = "addr64"
                elif "local ea" in body or (
                    shape.startswith("[") and shape.endswith("]")
                ):
                    kind = "addr"
                elif tg and len(op_syms) == 1:
                    kind = "target"
                elif any(x in self._pred_tables for x in op_syms):
                    kind = "pred"
                elif regs and not nums:
                    kind = "reg" if dst else "regsrc"
                elif nums:
                    kind = "num"
                else:
                    kind = "other"
                t = self.table(
                    f"op{disp}{pat}{''.join(b for _, b in spec)}",
                    [
                        f"@T@: {disp} is {pat}{(' & ' + c) if c else ''} {{ {b} }}"
                        for c, b in spec
                    ],
                )
                self.opkind[t] = kind
                if len(regs) == 1 and regs[0] in self._reg_field:
                    self._op_field[t] = self.fld(*self._reg_field[regs[0]])
                out.append(t)
            elif len(op) == 1 and op[0] in PCREL:
                # a PC-relative number fixed by the form: the text nvdisasm
                # printed is the target at address 0, so compute it here
                v = PCREL[op[0]]
                e = f"inst_start + {v:#x}" if v >= 0 else f"inst_start - {-v:#x}"
                t = self.table(
                    f"oppc{v}",
                    [f"@T@: val is epsilon [ val = {e}; ] {{ export *:8 val; }}"],
                )
                self.opkind[t] = "target"
                out.append(t)
            else:
                lit = "".join(x[1:-1] for x in op)
                body = f"export {lit};" if self.is_lit_reg(lit) else ""
                hx = re.match(r"^(-?)0x([0-9a-f]+)$", lit)
                if hx and int(hx.group(2), 16) < 1 << 32:
                    # a value made literal by a special-value form (IMAD.MOV's
                    # 0x1): nvdisasm prints integers in hex, floats never
                    v = int(hx.group(2), 16) * (-1 if hx.group(1) else 1)
                    body = f"export {v & 0xFFFFFFFF:#x}:4;"
                if lit[:1] == "!" and self.is_lit_reg(lit[1:]) and "P" in lit:
                    body = f"local nv:1 = !{lit[1:]}; export nv;"
                t = self.table(
                    f"oplit{disp}{body}",
                    [f"@T@: {disp} is epsilon {{ {body} }}"],
                )
                self.opkind[t] = "lit" if body else "other"
                if t in out:  # SLEIGH forbids naming one operand twice
                    t = self.table(
                        f"oplit{disp}{body}#{len(out)}",
                        [f"@T@: {disp} is epsilon {{ {body} }}"],
                    )
                    self.opkind[t] = "lit" if body else "other"
                out.append(t)
        return out

    def _is_reg_table(self, name: str) -> bool:
        return name in self._reg_tables or name in self._ureg_tables

    @staticmethod
    def emittable(m: M.Model) -> bool:
        for g in m.groups:
            if (
                g.numeric is None
                and not getattr(g, "literal", False)
                and len(g.bits) > M.ENUM_LIMIT
            ):
                return False
        return all(Emitter.emittable(c) for c in m.children)

    @staticmethod
    def effective(m: M.Model) -> dict[int, int]:
        """Bits every word this form's constructor matches agrees on, as
        SLEIGH sees them: the fixed bits, plus each bit on which all values of
        an enumerated group agree (SLEIGH merges a sub-table's constructors,
        so a bit that takes both values constrains nothing)."""
        eff = dict(m.fixed)
        for g in m.groups:
            if g.numeric is not None or getattr(g, "literal", False) or not g.values:
                continue
            for k, b in enumerate(g.bits):
                vals = {(v >> k) & 1 for v in g.values}
                if len(vals) == 1:
                    eff[b] = vals.pop()
        return eff

    @staticmethod
    def restrict(m: M.Model, parent: dict[int, int]) -> M.Model:
        """A child form narrowed to its parent's effective pattern.

        SLEIGH prefers a child over its parent only when the child's pattern
        is a special case of the parent's.  Each bit the parent constrains is
        therefore constrained in the child too: fixed when the child ignores
        it, or, inside one of the child's groups, by keeping only the values
        that agree with the parent.  Words this removes from the child are
        the parent's other children's (or nobody's)."""
        m2 = _copy.copy(m)
        m2.fixed = dict(m.fixed)
        m2.groups = list(m.groups)
        for b, v in parent.items():
            if b in m2.fixed:
                continue
            gi = next(
                (
                    i
                    for i, g in enumerate(m2.groups)
                    if b in g.bits and not getattr(g, "literal", False)
                ),
                None,
            )
            if gi is None:
                m2.fixed[b] = v
                continue
            g = m2.groups[gi]
            if g.numeric is not None:
                continue
            k = g.bits.index(b)
            keep = {x: t for x, t in g.values.items() if (x >> k) & 1 == v}
            if not keep or len(keep) == len(g.values):
                continue
            g2 = _copy.copy(g)
            g2.values = keep
            g2.rejected = set(g.rejected) | (set(g.values) - set(keep))
            m2.groups[gi] = g2
        return m2

    def model_tree(
        self, m: M.Model, tag: str, parent: dict[int, int] | None = None
    ) -> None:
        """Emit a form and its alias children, each child narrowed to its
        parent's effective pattern so that SLEIGH prefers it."""
        if parent:
            m = self.restrict(m, parent)
        self.form(m, tag)
        eff = self.effective(m)
        bits = self.split.get(tag)
        for i, c in enumerate(m.children):
            ct = f"{tag}.{i}"
            # a form split by a group (one constructor per value, each with
            # its own body) splits its children by the same group, so each
            # child piece stays a special case of its parent's piece
            if (
                bits
                and ct not in self.split
                and any(
                    tuple(g.bits) == bits and g.numeric is None and g.values
                    for g in c.groups
                )
            ):
                self.split[ct] = bits
            self.model_tree(c, ct, eff)
        # (64-bit words) the Pascal probe keeps a class's alternate root
        # forms on the model (m.alts); the others' are classes of their own
        for i, a in enumerate(getattr(m, "alts", []) if self.ctrl_slot else []):
            if Emitter.emittable(a):
                self.model_tree(a, f"{tag}#a{i}")

    @staticmethod
    def _settle_fields(ctor: str) -> str:
        """A raw field a body reads (pf_a_b, an operand of the constructor)
        that a derived constructor also constrains (pf_a_b=v) cannot be both
        in SLEIGH: it is that constant in every word the constructor
        matches, so the body reads the constant."""
        m = re.search(r"\bis (.*?) \{ build pred_exec;", ctor)
        if not m:
            return ctor
        pat = m.group(1)
        terms = [t.strip() for t in pat.split("&")]
        fixed = {
            mm.group(1): mm.group(2)
            for t in terms
            if (mm := re.fullmatch(r"(pf_\d+_\d+)=(\d+)", t))
        }
        both = [t for t in terms if t in fixed]
        if not both:
            return ctor
        pat2 = " & ".join(t for t in terms if t not in fixed)
        body = ctor[m.end(0) :]
        for f in both:
            body = re.sub(
                rf"\b{f}\b(:\d+)?", lambda x, f=f: f"{fixed[f]}{x.group(1) or ''}", body
            )
        return ctor[: m.start(1)] + pat2 + " { build pred_exec;" + body

    def write(self, path_prefix: str) -> None:
        with open(path_prefix + "_fields.sinc", "w") as f:
            f.write("\n".join(sorted(self.fields.values())) + "\n")
        out = []
        if {"UR8", "UR6B"} & set(self._attached.values()):
            out.append(
                f"define register offset=0x4000 size=4 [ {' '.join(UR8_EXTRA)} ];\n\n"
            )
        out.append(
            "\n".join(f"define pcodeop {p};" for p in sorted(self.pcodeops)) + "\n\n"
        )
        out.append("\n".join(self.attach) + "\n\n")
        for name, lines in self.tables.items():
            out.append("\n".join(lines) + "\n")
        out.append("\n")
        out.append("\n".join(self._settle_fields(c) for c in self.ctors))
        text = "".join(out)
        fold_re = os.environ.get("PROBE_FOLD")
        if fold_re:
            # value aliases under their parent form (fold.py); the unfolded
            # text stays beside it for fold_check.py
            import fold as F

            with open(path_prefix + ".unfolded", "w") as f:
                f.write(text)
            name = os.path.basename(path_prefix)
            sk = os.path.join(os.environ.get("PROBE_WORK", "."), f"fold_skip_{name}.txt")
            skip = set(open(sk).read().split()) if os.path.exists(sk) else set()
            text, _n = F.fold_text(text, fold_re, skip)
        with open(path_prefix + ".sinc", "w") as f:
            f.write(text)
