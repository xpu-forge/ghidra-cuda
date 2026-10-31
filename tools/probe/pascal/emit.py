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
}


def ranges_of(bits: list[int]) -> list[tuple[int, int]]:
    """Contiguous (lo, hi) runs of a sorted bit list, LSB first."""
    out = []
    for b in sorted(bits):
        if out and b == out[-1][1] + 1:
            out[-1] = (out[-1][0], b)
        else:
            out.append((b, b))
    return out


def q(s: str) -> str:
    s = s.replace("\u00a7", "")
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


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


def predict_self(m: M.Model, w: int) -> str | None:
    """m's rendering of w as this one form (no routing to child forms)."""
    for b, v in m.fixed.items():
        if ((w >> b) & 1) != v:
            return None
    return m.render({gi: M.group_value(w, g.bits) for gi, g in enumerate(m.groups)})


def form_words(m: M.Model, n: int, rng) -> list[int]:
    out = []
    for a in M._assigns(m, n, rng):
        w = m.word_for(a)
        for b, v in m.fixed.items():
            w = (w & ~(1 << b)) | (v << b)
        out.append(w)
    return out


def cross_scores(ms: list[M.Model], n: int = 32, force: dict | None = None):
    """How many words drawn from all of `ms` (optionally with `force` bits
    set) each model renders exactly as one form."""
    import random

    rng = random.Random(sum(m.seed for m in ms) & 0xFFFFFFFF)
    words = []
    for m in ms:
        words += form_words(m, n, rng)
    if force:
        for i, w in enumerate(words):
            for b, v in force.items():
                w = (w & ~(1 << b)) | (v << b)
            words[i] = w
    res = M.nv.decode(ms[0].arch, words)
    out = [0] * len(ms)
    for w, (k, t) in zip(words, res):
        if k != "ok" or "INVALID" in t:
            continue
        for i, m in enumerate(ms):
            p = predict_self(m, w)
            if p is not None and M.canon(p) == M.canon(t):
                out[i] += 1
    return out


# a constructor with a context constraint (cslot, islot) prints as a
# DisjointPattern{context : instruction}; only the instruction bits matter here
PAT_RE = re.compile(
    r"(?:InstructionPattern\{|DisjointPattern\{[01. ]+ : )([01. ]+)\}"
    r' table "instruction" constructor from (\S+):(\d+)'
)


def parse_pattern(s: str) -> dict[int, int]:
    """sleigh -l prints bytes in memory order, each byte MSB first."""
    bits = {}
    for i, byte in enumerate(s.split()):
        for j, ch in enumerate(byte):
            if ch in "01":
                bits[8 * i + 7 - j] = int(ch)
    return bits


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
    # register tables whose zero register prints nothing (c[0x0][R8] and
    # c[0x0][0x10]): display-only in the operand shape, but they carry a value
    _idx_tables: set = field(default_factory=set)
    # display-only tables (modifier names, operand prefixes) -> their texts
    _disp_texts: dict = field(default_factory=dict)
    # tags whose semantics stay the generic user operation (a precise body
    # ran differently from the hand-written grammar's)
    force_generic: set = field(default_factory=set)
    # tag -> [(pattern, body)]: copies of the form restricted to a
    # hand-written root's pattern, with that root's semantics
    copies: dict = field(default_factory=dict)
    skip: set = field(default_factory=set)  # tags left out (see build_merged)
    ctrl_slot: bool = False  # 64-bit words: control words share the opcode space
    _zero: dict = field(default_factory=dict)
    _reg_field: dict = field(default_factory=dict)
    opkind: dict = field(default_factory=dict)
    sem_override: dict = field(default_factory=dict)
    samples: dict = field(default_factory=dict)
    tags: list = field(default_factory=list)
    optabs_of: dict = field(default_factory=dict)
    pcodeops: set = field(default_factory=set)
    model_of: dict = field(default_factory=dict)
    # tag -> bits of a group to emit one constructor per value of, because
    # the hand-written grammar gives its values different semantics
    split: dict = field(default_factory=dict)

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
        for lo, hi in ranges_of(list(bits)):
            v = sum(bits[b] << (b - lo) for b in range(lo, hi + 1))
            out.append(f"{self.fld(lo, hi)}={v}")
        return out

    def value_constraint(self, gbits: list[int], v: int) -> list[str]:
        return self.constraint({b: (v >> k) & 1 for k, b in enumerate(gbits)})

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
            return self.numeric_table(g)
        render = {v: segs[si] for v, segs in g.values.items()}
        if not render:
            return None
        n = len(g.bits)
        contiguous = len(rs) == 1
        if contiguous and len(set(render.values())) > 1:
            rf = self.regfile_of(render)
            lo, hi = rs[0]
            if rf is not None and len(render) + len(g.rejected) == 1 << n:
                names, nb = REGFILES[rf]
                if nb == n:
                    fname = self.fld(lo, hi, "r" + rf.lower())
                    if fname not in self._attached:
                        self._attached[fname] = rf
                        self.attach.append(
                            f"attach variables [ {fname} ] [ {' '.join(names)} ];"
                        )
                    # values split off as alias children need no exclusion here:
                    # the children pin those bits, so SLEIGH prefers them anyway.
                    # (A `!=` constraint would expand to every other value.)
                    t = self.table(
                        f"wrap{fname}",
                        [f"@T@: {fname} is {fname} {{ export {fname}; }}"],
                    )
                    (self._ureg_tables if rf == "UR" else self._reg_tables).add(t)
                    self._reg_field[t] = (lo, hi)
                    if rf in ("P", "UP"):
                        self._pred_tables.add(t)
                    if rf in ("R", "UR"):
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
                        (self._ureg_tables if rf == "UR" else self._reg_tables).add(z)
                    return t
            if n <= 10:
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
                if (
                    n == 8
                    and all(render[v] == f"R{v}" for v in render if v < 255)
                    and any(render.get(v) == f"R{v}" for v in render)
                ):
                    reg = self.fld(lo, hi, "rr")
                    if reg not in self._attached:
                        self._attached[reg] = "R"
                        names_r, _nb = REGFILES["R"]
                        self.attach.append(
                            f"attach variables [ {reg} ] [ {' '.join(names_r)} ];"
                        )
                    raw = self.fld(lo, hi)
                    t = self.table(
                        f"idx{fname}",
                        [
                            f"@T@: {fname} is {fname} & {raw}=255 {{ export 0:4; }}",
                            f"@T@: {fname} is {fname} & {reg} {{ export {reg}; }}",
                        ],
                    )
                    self._idx_tables.add(t)
                    return t
                t = self.table(f"wrap{fname}", [f"@T@: {fname} is {fname} {{ }}"])
                self._disp_texts[t] = set(render.values())
                return t
        # general: one constructor per value
        lines = []
        for v, s in sorted(render.items()):
            cons = " & ".join(self.value_constraint(g.bits, v))
            disp = q(s) if s else ""
            lines.append(f"@T@: {disp} is {cons} {{ }}")
        t = self.table(f"seg{g.bits}{si}", lines)
        self._disp_texts[t] = set(render.values())
        return t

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
        # a float immediate is the top of a 64-bit pattern when it reaches past bit 32
        sz = 8 if (r.get("float") and r["shift"] + len(g.bits) > 32) else 4
        fsh = r["shift"] if r.get("float") else 0
        if r.get("pcrel"):
            inner = self.table(
                f"numv{g.bits}{r}",
                [f"@T@: val is {pat} [ val = {val}; ] {{ export *:8 val; }}"],
            )
            self._target_tables.add(inner)
        else:
            inner = self.table(
                f"numv{g.bits}{r}",
                [f"@T@: val is {pat} [ val = {val}; ] {{ export *[const]:{sz} val; }}"],
            )
        lines = []
        plus = r.get("plus")
        zero = r.get("zero_empty")
        if zero:
            zc = " & ".join(f"{f}=0" for f in fl)
            lines.append(f"@T@: is {zc} {{ export 0:{sz}; }}")
        elif r.get("zero_text") is not None:
            zc = " & ".join(f"{f}=0" for f in fl)
            zt = q(r["zero_text"]) if r["zero_text"] else ""
            lines.append(f"@T@: {zt} is {zc} {{ export 0:{sz}; }}")
        for v, text in sorted(r.get("special", {}).items()):
            vc = " & ".join(self.value_constraint(g.bits, v))
            lines.append(
                f"@T@: {q(text) if text else ''} is {vc} {{ export {v << fsh:#x}:{sz}; }}"
            )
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
        else:
            lines.append(f"@T@: {pre}{inner} is {inner} {{ export {inner}; }}")
        t = self.table(f"num{g.bits}{r}", lines)
        if r.get("pcrel"):
            self._target_tables.add(t)
        else:
            self._num_tables.add(t)
        return t

    # ---- constructors --------------------------------------------------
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
            self._disp_texts[t_] = {t[k].strip() for t in texts.values()}
            out.append((plo, phi, t_))
        return out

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
                    or self.split.get(tag) == tuple(g.bits)
                )
            ):
                self._expand(m, gi, tag)
                return
        # an operand nvdisasm omits for one value (zero, or a default such as
        # R2P's 0xffff): a form with that value pinned and no operand, and a
        # form that always prints it, so Ghidra's operand count matches
        for gi, g in enumerate(m.groups):
            r = g.numeric
            if r is None or len(g.segments) != 1 or r.get("float") or r.get("pcrel"):
                continue
            empty = [v for v, t in r.get("special", {}).items() if t == ""]
            if r.get("zero_empty") and 0 not in empty:
                empty.append(0)
            if not empty:
                continue
            lo, hi = g.segments[0]
            nmn = self._n_mn(m)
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
            if m.skel[:lo_].count("{") > m.skel[:lo_].count("}"):
                continue  # a member of a {...} list, not an optional operand
            texts = {v: t[0] for v, t in g.values.items()}
            lead = all((not t) or t.startswith(",") for t in texts.values())
            trail = all((not t) or t.endswith(",") for t in texts.values())
            withc = {v: t for v, t in texts.items() if t}
            if not withc or len(withc) == len(texts) or not (lead or trail):
                continue
            empty = [v for v, t in texts.items() if t == ""]
            for v in empty:
                m2 = _copy.copy(m)
                m2.fixed = dict(m.fixed)
                m2.fixed.update({b: (v >> k) & 1 for k, b in enumerate(g.bits)})
                m2.groups = m.groups[:gi] + m.groups[gi + 1 :]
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
                parts = self._comma_parts(g, si, a0, lo, hi)
                if parts:
                    # one segment that prints several operands ("RZ, R96"):
                    # a sub-table per operand, so Ghidra counts them apart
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
                        (segs[si] if g.numeric is None else " ").startswith(".")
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
                    sym = self.table(
                        f"alias{sym}{syms.count(sym)}", [f"@T@: {sym} is {sym} {{ }}"]
                    )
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
            optabs = self.operand_tables(ops, syms)
            disp += " " + ",".join(optabs)
        mn_syms = [x for x in mn if not x.startswith('"')]
        syms = mn_syms + optabs
        pins = dict(m.fixed)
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
        key = " & ".join(sorted(self.constraint(eff)))
        seen = self.__dict__.setdefault("_patterns", {})
        base = a0[0] if a0 else ""
        mods = [
            t
            for it in mn
            if it.startswith('"')
            for t in it[1:-1].split(".")
            if t and t != base
        ]
        # modifiers a mnemonic sub-table can print (.X, .64, .SAT ...): a
        # precise template must hold for every one of them
        vmods = {
            tok
            for x in mn
            if not x.startswith('"')
            for txt in self._disp_texts.get(x, {""})
            for tok in txt.split(".")
            if tok
        }
        sem = SEM.body(
            base,
            mods,
            [(t, self.opkind.get(t, "other")) for t in optabs],
            self.pcodeops,
            vmods=vmods,
            generic=tag in self.force_generic,
        )
        override = self.sem_override.get(tag)
        if override is not None:
            tb, extra = override
            sem = tb.replace("build pred_exec;", "")
            cons = cons + [x for x in extra if x not in cons]
        if tag in self.skip:
            return
        line = f"# {tag}: {m.text}\n:{disp} is {' & '.join(cons)} {{ build pred_exec; {sem} }}\n"
        if key in seen:
            idx, odisp, om = seen[key]
            if odisp != disp:
                self.__dict__.setdefault("dup_conflicts", []).append(
                    (tag, m.text, om.text)
                )
                a, b = cross_scores([m, om])
                if a > b:
                    self.ctors[idx] = line
                    seen[key] = (idx, disp, m)
                    self.model_of[tag] = m
            return
        seen[key] = (len(self.ctors), disp, m)
        self.ctors.append(line)
        for k, bits in enumerate(getattr(m, "rescue_bits", [])):
            # a copy restricted to the bits of a form that would take these
            # words and render them wrong (build_arch.observed_rescues)
            if any(pins.get(b_, v_) != v_ for b_, v_ in bits.items()):
                continue
            more = self.constraint(
                {b_: v_ for b_, v_ in bits.items() if b_ not in pins}
            )
            if more:
                self.ctors.append(
                    f"# {tag}!rs{k}: {m.text}\n:{disp} is {' & '.join(cons + more)}"
                    f" {{ build pred_exec; {sem} }}\n"
                )
        for k, cp in enumerate(self.copies.get(tag, [])):
            if cp is None:  # left out (see build_merged)
                continue
            pat, body = cp
            body = body.replace("build pred_exec;", "")
            self.ctors.append(
                f"# {tag}!hw{k}: {m.text}\n:{disp} is {' & '.join(cons)} & ({pat})"
                f" {{ build pred_exec; {body} }}\n"
            )
        self.tags.append(tag)
        self.model_of[tag] = m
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
        r"^(R([0-9]|[1-9][0-9]|1[0-9][0-9]|2[0-4][0-9]|25[0-4])|P[0-6])$"
    )

    def is_lit_reg(self, lit: str) -> bool:
        return lit in self.LIT_REGS or bool(self.LIT_REG_RE.match(lit))

    def operand_tables(self, items: list[str], syms: list[str]) -> list[str]:
        """Group display items into comma-separated operands; each operand
        becomes exactly one sub-table, so Ghidra's operand list matches the
        operands nvdisasm prints."""
        opers, cur, depth = [], [], 0
        for it in items:
            if it in (q("{"), q("["), q("(")):
                depth += 1
            elif it in (q("}"), q("]"), q(")")):
                depth -= 1
            if it == q(",") and depth <= 0:
                opers.append(cur)
                cur = []
            else:
                cur.append(it)
        opers.append(cur)
        out = []
        for oi, op in enumerate(opers):
            if oi > 0:
                op = [self._zero.get(it, it) for it in op]
            op_syms = [it for it in op if not it.startswith('"')]
            disp = "^".join(op) if op else '""'
            if op_syms:
                pat = " & ".join(dict.fromkeys(op_syms))
                regs = [x for x in op_syms if self._is_reg_table(x)]
                nums = [x for x in op_syms if x in self._num_tables]
                core = [
                    it
                    for it in op
                    if it.startswith('"')
                    or it in self._reg_tables
                    or it in self._num_tables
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
                body = ""
                idx = [x for x in op_syms if x in self._idx_tables]
                if shape.endswith("c[N][N]") or shape.endswith("c[N][N]|"):
                    b_, o_ = [x for x in core if x in self._num_tables][:2]
                    ix = f" + {idx[0]}" if len(idx) == 1 else ""
                    body = f"local ca:4 = ({b_} << 16) + {o_}{ix}; export *[constmem]:4 ca;"
                elif "cx[U][N]" in shape:
                    u_ = next(x for x in core if x in self._ureg_tables)
                    o_ = next(x for x in core if x in self._num_tables)
                    body = f"local ca:4 = (zext({u_}) << 16) + {o_}; export *[constmem]:4 ca;"
                elif (
                    shape.startswith("[")
                    and shape.endswith("]")
                    and len(regs) >= 1
                    and len(nums) <= 1
                ):
                    r_ = regs[0]
                    if ".64" in shape and r_ in self._reg_field:
                        lo_, hi_ = self._reg_field[r_]
                        raw = self.fld(lo_, hi_)
                        off = f" + sext({nums[0]})" if nums else ""
                        body = f"local rr:1 = {raw}; local ro:4 = zext(rr) * 4; local ea:8 = *[register]:8 ro{off}; export ea;"
                        op_syms = op_syms + [raw]
                        pat = " & ".join(dict.fromkeys(op_syms))
                    elif nums:
                        body = f"local ea:4 = {r_} + {nums[0]}; export ea;"
                    else:
                        body = f"export {r_};"
                elif len(regs) == 1 and not nums:
                    body = f"export {regs[0]};"
                elif (
                    len(nums) == 1
                    and not regs
                    and len(idx) == 1
                    and shape.startswith("[")
                    and shape.endswith("]")
                ):
                    body = f"local ea:4 = {idx[0]} + {nums[0]}; export ea;"
                elif len(nums) == 1 and not regs:
                    body = f"export {nums[0]};"
                elif len(op_syms) == 1 and op_syms[0] in self._ureg_tables:
                    body = f"export {op_syms[0]};"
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
                # a source printed with a modifier (-R, |R|, !P, R.H1) is not
                # the plain value its table exports: precise templates must not
                # read it as one
                shown = set().union(
                    *(self._disp_texts.get(x, set()) for x in op_syms)
                ) - {"", ".reuse"}
                modded = bool(
                    shown
                    or re.match(r"^[-|!~]", shape)
                    or shape.endswith("|")
                    or re.search(r"\.(H[01]|B[0-3]|CC)\b", shape)
                )
                if not body:
                    kind = "other"
                elif modded:
                    kind = "modsrc"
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
                    kind = "reg" if oi == 0 else "regsrc"
                elif nums:
                    kind = "num"
                else:
                    kind = "other"
                t = self.table(
                    f"op{disp}{pat}{body}", [f"@T@: {disp} is {pat} {{ {body} }}"]
                )
                self.opkind[t] = kind
                out.append(t)
            else:
                lit = "".join(x[1:-1] for x in op)
                body = f"export {lit};" if self.is_lit_reg(lit) else ""
                key = f"oplit{disp}{body}"
                t = self.table(key, [f"@T@: {disp} is epsilon {{ {body} }}"])
                if t in out:  # 'RZ, RZ': one sub-table cannot be two operands
                    t = self.table(
                        f"{key}#{len(out)}", [f"@T@: {disp} is epsilon {{ {body} }}"]
                    )
                self.opkind[t] = "lit" if body else "other"
                out.append(t)
        return out

    @staticmethod
    def _n_mn(m: M.Model) -> int:
        """Index of the first seed atom after the mnemonic."""
        first_space = m.text.find(" ")
        pos = 0
        for i, at in enumerate(m.skel):
            k = m.text.find(at, pos)
            if first_space >= 0 and k > first_space:
                return i
            pos = k + len(at)
        return len(m.skel)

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
        m.alts = [a for a in getattr(m, "alts", []) if Emitter.emittable(a)]
        return all(Emitter.emittable(c) for c in m.children)

    def resolve_conflicts(self, report: str, sinc_name: str) -> int:
        """Make one constructor of each pair `sleigh -l` cannot order more
        specific than the other.  SLEIGH folds only single-constructor
        sub-tables into a root pattern, so an alias child is not always more
        specific than its parent, and SLEIGH does not backtrack when its
        silent choice then fails.  The form that renders the overlapping
        words right (by nvdisasm) wins: it is split into a copy that also
        carries the loser's fixed bits, and copies that differ from the loser
        in one of them (disjoint from it).  Returns the number of pairs."""
        roots = []  # file line of each ctor's ':' line, in order
        n = 0
        txt = self._written.splitlines()
        for i, ln in enumerate(txt, 1):
            if ln.startswith(":"):
                roots.append(i)
        at = {ln: k for k, ln in enumerate(roots)}
        done: set[int] = set()
        new_ctors = {k: [c] for k, c in enumerate(self.ctors)}
        for blk in report.split("cannot be distinguished")[1:]:
            pats = PAT_RE.findall(blk)[:2]
            if len(pats) != 2 or all(f != sinc_name for _, f, _ in pats):
                continue
            (pa, fa, la), (pb, fb, lb) = pats
            if (fa == sinc_name) != (fb == sinc_name):
                # generated vs hand-written: the generated form takes the
                # overlap when it renders the overlapping words right
                if fb == sinc_name:
                    (pa, fa, la), (pb, fb, lb) = (pb, fb, lb), (pa, fa, la)
                kg = at.get(int(la))
                if kg is None or kg in done:
                    continue
                tg = self.ctors[kg].split(":", 1)[0][2:]
                mg = self.model_of.get(tg)
                if mg is None:
                    continue
                A, B = parse_pattern(pa), parse_pattern(pb)
                (sg,) = cross_scores([mg], 24, {**A, **B})
                D = sorted(b for b in B if b not in A)
                # many extra bits would split the form into as many copies;
                # leave such a conflict to SLEIGH's own ordering
                if sg < 20 or not D or len(D) > 4:
                    continue
                done.add(kg)
                n += 1
                new_ctors[kg] = self._specialise(kg, D, B)
                continue
            ka, kb = at.get(int(la)), at.get(int(lb))
            if ka is None or kb is None or ka in done or kb in done:
                continue
            ta = self.ctors[ka].split(":", 1)[0][2:]
            tb = self.ctors[kb].split(":", 1)[0][2:]
            ma, mb = self.model_of.get(ta), self.model_of.get(tb)
            if ma is None or mb is None:
                continue
            A, B = parse_pattern(pa), parse_pattern(pb)
            force = {b: v for b, v in {**A, **B}.items()}
            sa, sb = cross_scores([ma, mb], 24, force)
            if (sa, ta.count("."), -ka) >= (sb, tb.count("."), -kb):
                kw, W, L = ka, A, B
            else:
                kw, W, L = kb, B, A
            D = sorted(b for b in L if b not in W)
            if not D:
                continue
            done.update((ka, kb))
            n += 1
            new_ctors[kw] = self._specialise(kw, D, L)
        self.ctors = [c for k in sorted(new_ctors) for c in new_ctors[k]]
        return n

    def _specialise(self, k: int, D: list[int], L: dict[int, int]) -> list[str]:
        """Constructor k split into a copy with bits D as in pattern L, and
        copies that differ from L in exactly the first i-th bit of D."""
        head, body = self.ctors[k].split("\n:", 1)
        variants = [{b: L[b] for b in D}]
        for i in range(len(D)):
            v = {b: L[b] for b in D[:i]}
            v[D[i]] = 1 - L[D[i]]
            variants.append(v)
        out = []
        for v in variants:
            extra = " & ".join(self.constraint(v))
            out.append(f"{head}\n:" + body.replace(" is ", f" is {extra} & ", 1))
        return out

    def drop_identical(self, report: str, sinc_name: str) -> int:
        """Of two root constructors with identical patterns keep the one
        that renders their words right more often."""
        roots = [
            i
            for i, ln in enumerate(self._written.splitlines(), 1)
            if ln.startswith(":")
        ]
        at = {ln: k for k, ln in enumerate(roots)}
        drop: set[int] = set()
        pairs = [
            re.findall(r"constructor from (\S+):(\d+)", blk)[:2]
            for blk in report.split("identical patterns")[1:]
        ]
        # the compiler's own report: consecutive "file:line: Constructors with
        # identical patterns" lines name one pair
        errs = re.findall(
            r"ERROR (\S+):(\d+): Constructors with identical patterns", report
        )
        pairs += [errs[i : i + 2] for i in range(0, len(errs) - 1, 2)]
        for locs in pairs:
            if len(locs) != 2:
                continue
            gen = [int(ln) for f, ln in locs if f == sinc_name]
            if len(gen) == 1:
                # a generated form identical to a hand-written root that was
                # kept on purpose: the hand-written root keeps the words
                k = at.get(gen[0])
                if k is not None:
                    drop.add(k)
                continue
            if len(gen) != 2:
                continue
            ka, kb = at.get(int(locs[0][1])), at.get(int(locs[1][1]))
            if ka is None or kb is None or ka == kb or drop & {ka, kb}:
                continue
            ta = self.ctors[ka].split(":", 1)[0][2:]
            tb = self.ctors[kb].split(":", 1)[0][2:]
            ma, mb = self.model_of.get(ta), self.model_of.get(tb)
            if "!hw" in ta or "!hw" in tb:
                # a root-restricted copy as wide as a form: the copy carries
                # the hand-written semantics, so the plain form goes
                if "!hw" in ta and "!hw" in tb:
                    drop.add(kb)
                else:
                    drop.add(kb if "!hw" in ta else ka)
                continue
            if ma is None or mb is None:
                drop.add(kb)
                continue
            sa, sb = cross_scores([ma, mb], 24)
            drop.add(kb if (sa, -ka) >= (sb, -kb) else ka)
        self.ctors = [c for k, c in enumerate(self.ctors) if k not in drop]
        return len(drop)

    def model_tree(self, m: M.Model, tag: str) -> None:
        self.form(m, tag)
        for i, c in enumerate(m.children):
            self.model_tree(c, f"{tag}.{i}")
        for i, a in enumerate(getattr(m, "alts", [])):
            self.model_tree(a, f"{tag}~{i}")

    def write(self, path_prefix: str) -> None:
        with open(path_prefix + "_fields.sinc", "w") as f:
            f.write("\n".join(sorted(self.fields.values())) + "\n")
        with open(path_prefix + ".sinc", "w") as f:
            f.write(
                "\n".join(f"define pcodeop {p};" for p in sorted(self.pcodeops))
                + "\n\n"
            )
            f.write("\n".join(self.attach) + "\n\n")
            for name, lines in self.tables.items():
                f.write("\n".join(lines) + "\n")
            f.write("\n")
            f.write("\n".join(self.ctors))
        self._written = open(path_prefix + ".sinc").read()
