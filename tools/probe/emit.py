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
    _zero: dict = field(default_factory=dict)
    _reg_field: dict = field(default_factory=dict)
    opkind: dict = field(default_factory=dict)
    sem_override: dict = field(default_factory=dict)
    skip: set = field(default_factory=set)  # tags left out (pattern clashes)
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
            while hi - lo >= 32:
                runs.append((lo, lo + 31))
                lo += 32
            runs.append((lo, hi))
        for lo, hi in runs:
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
                return self.table(f"wrap{fname}", [f"@T@: {fname} is {fname} {{ }}"])
        # general: one constructor per value
        lines = []
        for v, s in sorted(render.items()):
            cons = " & ".join(self.value_constraint(g.bits, v))
            disp = q(s) if s else ""
            lines.append(f"@T@: {disp} is {cons} {{ }}")
        return self.table(f"seg{g.bits}{si}", lines)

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
        if r.get("pcrel"):
            inner = self.table(
                f"numv{g.bits}{r}",
                [f"@T@: val is {pat} [ val = {val}; ] {{ export *:8 val; }}"],
            )
            self._target_tables.add(inner)
        else:
            sz = 8 if (r.get("float") and r["shift"] + len(g.bits) > 32) else 4
            inner = self.table(
                f"numv{g.bits}{r}",
                [f"@T@: val is {pat} [ val = {val}; ] {{ export *[const]:{sz} val; }}"],
            )
        lines = []
        plus = r.get("plus")
        zero = r.get("zero_empty")
        if zero:
            zc = " & ".join(f"{f}=0" for f in fl)
            lines.append(f"@T@: is {zc} {{ export 0:4; }}")
        if plus == 2 or (plus == 1 and not r["signed"]):
            lines.append(f'@T@: "+"^{inner} is {inner} {{ export {inner}; }}')
        elif plus == 1:
            hi = rs[-1][1]
            sg = f"{self.prefix}f_{hi}_{hi}_sgn"
            self.fields[sg] = f"    {sg} = ({hi},{hi})"
            lines.append(f'@T@: "+"^{inner} is {inner} & {sg}=0 {{ export {inner}; }}')
            lines.append(f"@T@: {inner} is {inner} & {sg}=1 {{ export {inner}; }}")
        else:
            lines.append(f"@T@: {inner} is {inner} {{ export {inner}; }}")
        t = self.table(f"num{g.bits}{r}", lines)
        if r.get("pcrel"):
            self._target_tables.add(t)
        else:
            self._num_tables.add(t)
        return t

    # ---- constructors --------------------------------------------------
    @staticmethod
    def _copies(m: M.Model, gi: int):
        """(value, form) per value of group gi, its text made literal."""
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
            yield v, m2

    def _expand(self, m: M.Model, gi: int, tag: str) -> None:
        """One form per value of group gi, its text made literal."""
        for v, m2 in self._copies(m, gi):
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
                    or self.split.get(tag) == tuple(g.bits)
                )
            ):
                self._expand(m, gi, tag)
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
        sem = SEM.body(
            base,
            mods,
            [(t, self.opkind.get(t, "other")) for t in optabs],
            self.pcodeops,
            # a modifier printed by a sub-table could be .64, .X, .WIDE ...
            open_mods=bool(mn_syms),
        )
        override = self.sem_override.get(tag)
        if override is not None:
            tb, extra = override
            sem = tb.replace("build pred_exec;", "")
            cons = cons + [x for x in extra if x not in cons]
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
        self.optabs_of[tag] = optabs
        import random as _r

        rng = _r.Random(hash(tag) & 0xFFFF)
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

    def operand_tables(self, items: list[str], syms: list[str]) -> list[str]:
        """Group display items into comma-separated operands; each operand
        becomes exactly one sub-table, so Ghidra's operand list matches the
        operands nvdisasm prints."""
        opers, cur = [], []
        for it in items:
            if it == q(","):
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
                if shape.endswith("c[N][N]") or shape.endswith("c[N][N]|"):
                    b_, o_ = [x for x in core if x in self._num_tables][:2]
                    body = f"local ca:4 = ({b_} << 16) + {o_}; export *[constmem]:4 ca;"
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
                # a sign, negation or absolute value the export leaves out
                # (-R15, !P0, |R10|, ~R3): the operand's value is not what the
                # instruction uses, so no template may read it as one
                negated = any(ch in shape for ch in ("-", "!", "|", "~")) or any(
                    any(
                        f'"{ch}"' in ln or f'"{ch}"^' in ln
                        for ln in self.tables.get(x, [])
                        for ch in ("-", "!", "|", "~")
                    )
                    for x in op_syms
                    if not self._is_reg_table(x)
                    and x not in self._num_tables
                    and x not in self._target_tables
                )
                if not body:
                    kind = "other"
                elif negated:
                    kind = "mod"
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
                t = self.table(
                    f"oplit{disp}{body}", [f"@T@: {disp} is epsilon {{ {body} }}"]
                )
                self.opkind[t] = "lit" if body else "other"
                out.append(t)
        # two operands printing the same field (SUATOM's R96 twice) would be
        # one symbol named twice, which SLEIGH forbids: wrap the repeats
        for i, t in enumerate(out):
            if t in out[:i]:
                body = f"export {t};" if self.opkind[t] != "other" else ""
                t2 = self.table(f"oprep{t}{i}", [f"@T@: {t} is {t} {{ {body} }}"])
                self.opkind[t2] = self.opkind[t]
                out[i] = t2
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
        self,
        m: M.Model,
        tag: str,
        parent: dict[int, int] | None = None,
        kids: list | None = None,
        cut: dict[int, int] | None = None,
        once: set | None = None,
    ) -> None:
        """Emit a form and its alias children, each child narrowed to its
        parent's effective pattern so that SLEIGH prefers it."""
        if parent:
            m = self.restrict(m, parent)
        kids = m.children if kids is None else kids
        split = self.split.get(tag)
        gi = next(
            (
                i
                for i, g in enumerate(m.groups)
                if split is not None
                and tuple(g.bits) == split
                and g.numeric is None
                and not getattr(g, "literal", False)
            ),
            None,
        )
        if gi is not None and kids:
            # a form split per value of a group keeps its alias children: each
            # copy gets its own children, narrowed to that value, so SLEIGH
            # still prefers them over the copy
            once = set() if once is None else once
            for v, m2 in self._copies(m, gi):
                c2 = dict(cut or {})
                c2.update({b: (v >> k) & 1 for k, b in enumerate(m.groups[gi].bits)})
                self.model_tree(m2, f"{tag}[{v}]", None, kids, c2, once)
            return
        self.form(m, tag)
        eff = self.effective(m)
        for i, c in enumerate(kids):
            if cut and not self.agrees(c, cut):
                continue
            if cut:
                # a descendant whose pattern does not pin the split bits (they
                # sit in one of its numbers) would come out the same under
                # every copy: emit it once
                rc = self.restrict(c, eff)
                if not all(b in self.effective(rc) for b in cut):
                    if id(c) in once:
                        continue
                    once.add(id(c))
            self.model_tree(c, f"{tag}.{i}", eff, None, cut, once)

    @staticmethod
    def agrees(c: M.Model, eff: dict[int, int]) -> bool:
        """Whether child form c can take a word with the split values `eff`:
        no fixed bit and no group of c excludes them outright."""
        if any(c.fixed.get(b, v) != v for b, v in eff.items()):
            return False
        for g in c.groups:
            if g.numeric is not None or getattr(g, "literal", False) or not g.values:
                continue
            pins = [(k, eff[b]) for k, b in enumerate(g.bits) if b in eff]
            if pins and not any(
                all((x >> k) & 1 == v for k, v in pins) for x in g.values
            ):
                return False
        return True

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
