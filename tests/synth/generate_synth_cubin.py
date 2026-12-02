#!/usr/bin/env python3
"""Synthesize a CUDA ELF cubin that exercises every constructor in a SLEIGH
grammar, plus an expected-mnemonic manifest.

This drives the per-ISA grammar self-test. For each `:MNEMONIC ... is op_full=...`
constructor in the grammar's .sinc files, we emit canonical instruction bytes
that satisfy the constructor's bit-pattern constraints (opcode + any required
mod_bit / hi_cmp / hi_sr_idx / cmp_op / cbuf_bank / etc.). The cubin is then
loaded via Ghidra's analyzeHeadless and a verifier script checks that every
instruction decoded to the expected mnemonic prefix.

Invocation:
    python3 generate_synth_cubin.py <slaspec_path> <out_cubin_path> <out_manifest_path>

What the generator produces:
    - A minimal valid CUDA ELF (EM_CUDA, e_flags = SM code) with a single
      .text.kernel0 section containing the synthesized instruction stream.
    - A JSON manifest mapping each instruction's address (offset within the
      .text section) to its expected mnemonic prefix.

Important constraints/limits:
    - Catch-all `UNKNOWN` constructors (no opcode constraint) are skipped.
    - Pascal control words (op_top=0) are emitted automatically every 4th
      slot to satisfy the SCHED constructor's pattern.
    - Constructors with dynamic mnemonics (e.g. `:"ISETP."^hi_cmp_disp ...`)
      use the static prefix as the expected match; the verifier checks
      startsWith() rather than exact equality.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Architecture metadata — which SM code / format width / pspec each variant uses
# ---------------------------------------------------------------------------
SM_CODES = {
    "sm_60": 0x3C,
    "sm_61": 0x3D,
    "sm_62": 0x3E,
    "sm_70": 0x46,
    "sm_72": 0x48,
    "sm_75": 0x4B,
    "sm_80": 0x50,
    "sm_86": 0x56,
    "sm_88": 0x58,
    "sm_89": 0x59,
    "sm_90": 0x5A,
    "sm_100": 0x64,
    "sm_101": 0x65,
    "sm_103": 0x67,
    "sm_110": 0x6E,
    "sm_120": 0x78,
    "sm_121": 0x79,
}

# SM variants whose grammar uses the 64-bit (Pascal) instruction encoding
PASCAL_VARIANTS = {"sm_60", "sm_61", "sm_62"}


# ---------------------------------------------------------------------------
# Constructor extraction
# ---------------------------------------------------------------------------
@dataclass
class Constructor:
    mnemonic: str  # static prefix expected from the disassembler
    op_full: int  # primary opcode value
    constraints: dict[str, int] = field(default_factory=dict)
    source: str = ""  # "sass_int.sinc:96" — for diagnostics
    reg_operand_count: int = (
        0  # # of register fields in the `is` clause (rd/rs1/rs2/rs3/ra/rb/rc/hi_rs)
    )
    pred_operand_count: int = 0  # # of predicate fields (hi_pd / pd)
    addr64_count: int = 0  # # of `& addr64` sub-table refs (each renders as "RZ.64")
    expects_pcode: bool = False  # body has assignment / call → expect >= 1 p-code op
    expected_pcode_op: str = (
        ""  # spot-check: substring expected somewhere in p-code dump
    )


# Capture every constructor between `:` (start of header) and the body `{`.
# We tolerate multi-line headers — the `is` clause often wraps onto continuation lines.
_CTOR_FULL_RE = re.compile(
    r"""
    ^\s*:                                   # start of constructor
    \s*(?P<head>"[^"]+"|[A-Za-z0-9_.]+)     # mnemonic (quoted-string or bare ident)
    [^\n{]*?                                # rest of operands
    \bis\b                                  # `is` keyword
    (?P<is_clause>.*?)                      # constraint expression (non-greedy)
    (?:                                     # body — optional, multi-line `{ ... }`
        \{(?P<body>.*?)\}
    |   ;\s*$                               # or a bare `;` continuation marker
    )
    """,
    re.VERBOSE | re.DOTALL | re.MULTILINE,
)
_CONSTRAINT_RE = re.compile(r"(\w+)\s*=\s*(0x[0-9A-Fa-f]+|\d+)")
_INCLUDE_RE = re.compile(r'^\s*@include\s+"([^"]+)"', re.MULTILINE)
# Detect `^hi_cmp_disp` etc — strips the dynamic suffix to leave just the static prefix
_DYNAMIC_TAIL_RE = re.compile(r"\^[A-Za-z_]\w*$")

# Field references in the `is` clause that bind a register operand. We count
# `& field` occurrences to know how many register names should appear in the
# disassembled text. Sub-table refs like `addr64` and `cbuf_src` aren't
# registers themselves but expand to register-bearing forms (`RZ.64`, etc).
_REG_FIELDS = (
    "rd",
    "rs1",
    "rs2",
    "rs3",
    "ra",
    "rb",
    "rc",
    "hi_rs",
    # Pascal float/memory constructors use the `pinstr64b` token overlay
    # declared in sass_pascal_float.sinc (correct Rd/Ra byte positions).
    "pb_rd",
    "pb_ra",
    "pb_rb",
    "pb_rc",
)
_PRED_FIELDS = ("hi_pd", "pd")
_FIELD_REF_RE = re.compile(r"&\s*(\w+)\b")

# Spot-check map: expected p-code op string (Ghidra's op-name form) for known
# instructions. Verifier searches the dumped p-code for this substring as a
# sanity check that the semantic body actually fired. Empty string = no check.
_SPOT_CHECKS = {
    "MOV": "COPY",
    "IADD3": "INT_ADD",
    "IADD": "INT_ADD",
    "IADD32I": "INT_ADD",
    "IMUL": "INT_MULT",
    "IMAD": "INT_ADD",  # IMAD compiles to MULT + ADD; ADD is enough
    "FADD": "FLOAT_ADD",
    "FMUL": "FLOAT_MULT",
    "FFMA": "FLOAT_ADD",
    "DADD": "FLOAT_ADD",
    "DMUL": "FLOAT_MULT",
    "DFMA": "FLOAT_ADD",
    "LDG": "LOAD",
    "STG": "STORE",
    "LDS": "LOAD",
    "STS": "STORE",
    "LDC": "LOAD",
    "LDL": "LOAD",
    "STL": "STORE",
    "BRA": "BRANCH",
    "EXIT": "RETURN",
    "RET": "RETURN",
    "POPC": "POPCOUNT",
    "SHL": "INT_LEFT",
    "SHR": "INT_SRIGHT",
}


def _extract_static_prefix(head: str) -> str:
    """Get the static mnemonic prefix from a constructor head.

    Examples:
        IADD3                          -> IADD3
        "ISETP."^hi_cmp_disp           -> ISETP.
        "BARRIER.CLUSTER.WAIT"         -> BARRIER.CLUSTER.WAIT
    """
    head = head.strip()
    if head.startswith('"'):
        # Quoted prefix — keep contents only
        m = re.match(r'"([^"]+)"', head)
        return m.group(1) if m else head
    # Bare identifier — strip any dynamic-suffix marker the regex might have caught
    return _DYNAMIC_TAIL_RE.sub("", head)


def _body_expects_pcode(body: str) -> bool:
    """Return True if the constructor body has substantive semantic content.

    Bodies that only `build pred_exec;` or contain comments expect 0 p-code ops
    when matched with PT (always-true) predicate. Anything with an assignment,
    a goto, or a return statement should produce >= 1 p-code op.

    Note: void pcodeop calls with all-constant args (e.g. BSSY's
    `BarrierSync(imm32:4)`, BSYNC's `BarrierSync(0:4)`) get elided by
    Sleigh's optimizer and produce 0 p-code at runtime. We deliberately
    do NOT treat a bare `name(args);` call as "expects p-code" — the
    register-reading variants like BAR.SYNC's `BarrierSync(rs1:4)` show
    up because rs1 is a register READ, which Sleigh always materializes
    (the read is what survives, not the call). Use `=` (any assignment)
    as the canonical "this body emits work" signal.
    """
    if not body:
        return False
    # Strip comments
    cleaned = re.sub(r"#[^\n]*", "", body)
    cleaned = cleaned.strip()
    if not cleaned:
        return False
    # `build pred_exec;` alone — no p-code under PT
    cleaned = re.sub(r"build\s+\w+\s*;", "", cleaned).strip()
    if not cleaned:
        return False
    # An explicit assignment (=, including += -= etc), a goto, or a return
    # are guaranteed to materialize at least one p-code op. Pure void
    # pcodeop calls aren't a reliable signal.
    return bool(re.search(r"=|goto|return\b", cleaned))


_DEFINE_RE = re.compile(r"^\s*@define\s+(\w+)", re.MULTILINE)
_PP_RE = re.compile(r"^\s*@(ifdef|ifndef|else|endif)(?:\s+(\w+))?\s*$")


def apply_preprocessor(text: str, defines: set[str]) -> str:
    """Resolve @ifdef / @ifndef / @else / @endif against `defines`.

    SLEIGH's own preprocessor runs before the compiler, so the constructor
    parser has to do the same or it will pick up constructors that are
    compiled out for this architecture (e.g. the split-displacement BRA that
    only sm_90+ enables). Excluded lines are blanked rather than deleted so
    reported line numbers stay accurate.
    """
    out: list[str] = []
    stack: list[tuple[bool, bool]] = []  # (this_branch_active, any_branch_taken)
    for line in text.splitlines():
        m = _PP_RE.match(line)
        if m:
            kind, name = m.group(1), m.group(2)
            if kind in ("ifdef", "ifndef"):
                cond = (name in defines) if kind == "ifdef" else (name not in defines)
                parent = all(a for a, _ in stack)
                stack.append((cond and parent, cond))
            elif kind == "else":
                if stack:
                    _, taken = stack.pop()
                    parent = all(a for a, _ in stack)
                    stack.append((not taken and parent, True))
            elif kind == "endif":
                if stack:
                    stack.pop()
            out.append("")
            continue
        out.append(line if all(a for a, _ in stack) else "")
    return "\n".join(out)


def parse_sinc(sinc_path: Path, defines: set[str] | None = None) -> list[Constructor]:
    """Walk a .sinc file and return all constructors that bind a concrete opcode."""
    text = apply_preprocessor(sinc_path.read_text(), defines or set())
    out: list[Constructor] = []
    for header_match in _CTOR_FULL_RE.finditer(text):
        head = header_match.group("head")
        is_clause = header_match.group("is_clause")
        body = header_match.group("body") or ""
        constraints = {
            k: int(v, 16) if v.startswith("0x") else int(v)
            for k, v in _CONSTRAINT_RE.findall(is_clause)
        }
        # `pb_op` is the pinstr64b-token spelling of `op_full` (same bits
        # [63:48], different token) used by the Pascal float/memory grammar.
        if "pb_op" in constraints and "op_full" not in constraints:
            constraints["op_full"] = constraints.pop("pb_op")
        if "op_full" not in constraints:
            # Catch-all, sub-table, or pred_exec sub-constructor — skip.
            continue
        if head in ("pred_exec", "SCHED", "UNKNOWN"):
            continue
        # Inventory field references for the operand-count check.
        # Fields constrained to a fixed value (e.g. `& rs1=0x50`) are NOT free
        # operands — they render as the attached name (e.g. "SR_CLOCKLO"), not
        # as RZ — so we subtract them from the count.
        field_refs = _FIELD_REF_RE.findall(is_clause)
        reg_count = sum(
            1 for f in field_refs if f in _REG_FIELDS and f not in constraints
        )
        # A Pascal address register filled with RZ is no register at all:
        # nvdisasm prints the address alone (`LDG.E.U8 RZ, [0xf800ff]`), so
        # the base inside the brackets adds no RZ to the text.
        display = text[header_match.start() : header_match.start("is_clause")]
        if re.search(r"\[\s*pb_ra\b", display) and "pb_ra" not in constraints:
            reg_count -= 1
        pred_count = sum(
            1 for f in field_refs if f in _PRED_FIELDS and f not in constraints
        )
        addr64_count = sum(1 for f in field_refs if f == "addr64")
        line_no = text[: header_match.start()].count("\n") + 1
        mnemonic = _extract_static_prefix(head)
        spot = _SPOT_CHECKS.get(mnemonic.rstrip("."), "")
        out.append(
            Constructor(
                mnemonic=mnemonic,
                op_full=constraints["op_full"],
                constraints=constraints,
                source=f"{sinc_path.name}:{line_no}",
                reg_operand_count=reg_count,
                pred_operand_count=pred_count,
                addr64_count=addr64_count,
                expects_pcode=_body_expects_pcode(body),
                expected_pcode_op=spot,
            )
        )
    return out


def parse_slaspec(slaspec_path: Path) -> list[Constructor]:
    """Resolve the slaspec to its included .sinc files and parse each.

    The lax-decode fallback constructors (mnemonic suffix `.NS` —
    sass_int.sinc:1219+) intentionally share opcodes with the strict
    canonical-bytes variants higher in the file. They only win the
    decoder's decision tree when the strict variant's extra `ctrl_*` /
    `hi_*` constraints don't match — and now that synth_volta stamps
    every constraint the parser captured (including `mov_lanemask`,
    `ctrl_waitb`, etc.), the strict form always wins. Skip the .NS
    form when its opcode is already covered by a strict variant so the
    verifier expects the strict mnemonic (MOV, not MOV.NS).

    A few .NS constructors live at *unique* opcodes (ISETPI/ISETPU at
    0x80C/0xC0C, STG at 0x986) — keep those: they're the only
    constructor for that opcode, so they're what synth must verify.
    """
    text = slaspec_path.read_text()
    defines = set(_DEFINE_RE.findall(text))
    sinc_paths = [slaspec_path.parent / inc for inc in _INCLUDE_RE.findall(text)]
    constructors: list[Constructor] = []
    for sp in sinc_paths:
        if not sp.exists():
            print(f"warning: included file not found: {sp}", file=sys.stderr)
            continue
        constructors.extend(parse_sinc(sp, defines))

    strict_opcodes = {c.op_full for c in constructors if ".NS" not in c.mnemonic}
    return [
        c
        for c in constructors
        if ".NS" not in c.mnemonic or c.op_full not in strict_opcodes
    ]


# ---------------------------------------------------------------------------
# Instruction synthesis
# ---------------------------------------------------------------------------
# Map from instr128 token field name -> (lo_or_hi, bit_offset_within_half, width).
# Lifted from sass_base.sinc's `define token instr128(128)` declaration.
# Register fields (rd, rs1, rs2, rs3, hi_rs) get their own RZ default below.
_VOLTA_FIELD_BITS = {
    # --- pass4 encoding-space fields (see the matching blocks in
    # sass_base.sinc). Every one of these was established by driving the
    # field through `nvdisasm --binary` rather than found in a cubin. ---
    "hf_coff_w": ("lo", 40, 14),  # bits 53-40 — ALU constant offset / 4
    "hf_sat": ("hi", 13, 1),  # bit 77     — FADD/FMUL/FFMA .SAT
    "hf_mufu16": ("hi", 9, 1),  # bit 73     — MUFU .F16
    "g_shf_wrap": ("hi", 11, 1),  # bit 75     — SHF/USHF .W
    "g_lop3_pand": ("hi", 16, 1),  # bit 80     — LOP3 .PAND
    "g_cbuf_ur": ("hi", 27, 1),  # bit 91     — cx[URn][off] constant form
    "mem_ltc": ("hi", 4, 2),  # bits 69-68 — LDG .LTC64B/.LTC128B/.LTC256B
    "mem_evict": ("hi", 20, 3),  # bits 86-84 — LDG eviction priority
    "mem_psrc": ("hi", 0, 4),  # bits 67-64 — LDG trailing source predicate
    # --- end pass4 encoding-space fields ---
    # --- round-2 fields (see the matching blocks in sass_base.sinc) ---
    # A field the generator does not know is emitted as zero, so any
    # constructor pinning it to a non-zero value is built with bits that
    # match nothing and comes back UNKNOWN.
    "r2f_f32se": ("lo", 52, 12),
    "r2f_f64se": ("lo", 52, 12),
    "r2f_immlo": ("lo", 32, 20),
    "r2f_h0se": ("lo", 39, 9),
    "r2f_h0lo": ("lo", 32, 7),
    "r2f_h1se": ("lo", 55, 9),
    "r2f_h1lo": ("lo", 48, 7),
    "r2f_f2f_dst": ("hi", 11, 2),
    "r2f_f2f_src": ("hi", 20, 2),
    "r2f_i2f_w": ("hi", 20, 2),
    "r2m_seml": ("hi", 13, 4),
    "r2m_sems": ("hi", 13, 4),
    "r2m_semt": ("hi", 13, 4),
    "r2i_carry_x": ("hi", 10, 1),
    "r2i_pacc2b": ("hi", 13, 3),
    "r2i_pacc2b_raw": ("hi", 13, 3),
    "r2i_upacc2b": ("hi", 13, 3),
    "r2i_pacc2b_neg": ("hi", 16, 1),
    "r2i_pd2_raw": ("hi", 20, 3),
    "r2x_redux_op": ("hi", 14, 3),
    "r2x_depbar_form": ("lo", 47, 1),
    "r2x_depbar_sb": ("lo", 44, 3),
    "r2x_depbar_sbn": ("lo", 44, 3),
    "r2x_depbar_cnt": ("lo", 38, 6),
    "r2x_depbar_set": ("lo", 32, 6),
    "r2x_b2r_mode": ("hi", 14, 2),
    "r2x_sgxt_w": ("hi", 11, 1),
    # --- end round-2 fields ---
    # --- pass3-mem fields (see the matching block in sass_base.sinc) ---
    # ("lo", bit, width) for bits 0-63; ("hi", bit-64, width) for bits 64-127.
    "p3m_cs2r_w": ("hi", 16, 1),  # bit 80     — CS2R 64-bit vs ".32"
    "p3m_atom_off23": ("lo", 40, 23),  # bits 62-40 — Blackwell ATOMG displacement
    "p3m_mem_ur_off": ("hi", 7, 1),  # bit 71     — RED uniform addend, active low
    "p3m_tex_hnd": ("lo", 40, 14),  # bits 53-40 — TEX texture handle
    "p3m_tex_smp": ("lo", 54, 5),  # bits 58-54 — TEX sampler index
    "p3m_tex_sb": ("lo", 59, 2),  # bits 60-59 — TEX .SCR / .B
    "p3m_tex_dim": ("lo", 61, 3),  # bits 63-61 — TEX dimensionality
    "p3m_tex_cm": ("hi", 8, 4),  # bits 75-72 — TEX component mask
    "p3m_tex_off": ("hi", 12, 3),  # bits 78-76 — TEX .AOFFI / .DC / .NDV
    "p3m_tex_fmt": ("hi", 15, 2),  # bits 80-79 — TEX .F16.RN / .F16.RZ
    "p3m_tex_ex": ("hi", 20, 3),  # bits 86-84 — TEX .EF / .EL / .LU / .EU / .NA
    "p3m_tex_lod": ("hi", 23, 4),  # bits 90-87 — TEX LOD mode x .NODEP
    "p3m_tex_r91": ("hi", 27, 1),  # bit 91     — TEX reserved, must be 0
    # --- end pass3-mem fields ---
    # --- pass3-alu fields (see the matching block in sass_base.sinc) ---
    # ("lo", bit, width) for bits 0-63; ("hi", bit-64, width) for bits 64-127.
    # p3a_cdisp (34,81) straddles the two halves, but no constructor pins it
    # -- it is only ever an operand -- so it needs no entry here.
    "p3a_bar_idx": ("lo", 54, 4),
    "p3a_bar_cnt": ("lo", 42, 12),
    "p3a_bar_cntr": ("lo", 42, 12),
    "p3a_bar_red": ("hi", 10, 2),
    "p3a_bar_mode": ("hi", 13, 3),
    "p3a_bar_defer": ("hi", 16, 1),
    "p3a_ret_abs": ("hi", 21, 1),
    "p3a_nodec": ("hi", 22, 1),
    "p3a_call_ur": ("hi", 27, 1),
    "p3a_prmt_mode": ("hi", 8, 3),
    "p3a_p2r_lane": ("hi", 12, 2),
    "p3a_mov64": ("hi", 16, 1),
    # --- end pass3-alu fields ---
    "mov_lanemask": ("hi", 8, 4),
    "hi_signbit": ("hi", 9, 1),
    "hi_cmp": ("hi", 12, 3),
    "hi_cmp_disp": ("hi", 12, 3),
    "hi_pacc": ("hi", 4, 3),  # bits 68-70 → hi-half bits 4-6
    "hi_pacc_neg": ("hi", 7, 1),
    "hi_sr_idx": ("hi", 8, 8),
    "hi_stg_flags_lo": ("hi", 8, 8),
    "hi_redux_mode": ("hi", 8, 8),
    "hi_stg_flag_bit84": ("hi", 20, 1),
    "hi_pd": ("hi", 17, 3),
    "hi_pd2": ("hi", 20, 3),
    "hi_bit87": ("hi", 23, 1),
    "hi_xtra_lo": ("hi", 24, 3),
    # scheduling word: bits 105-125 (see ctrl_* in sass_base.sinc)
    "ctrl_stall": ("hi", 41, 4),
    "ctrl_yield": ("hi", 45, 1),
    "ctrl_wrtdb": ("hi", 46, 3),
    "ctrl_readb": ("hi", 49, 3),
    "ctrl_waitb": ("hi", 52, 6),
    "ctrl_reuse": ("hi", 58, 4),
    "cbuf_bank": ("lo", 46, 5),
    "cbuf_offset": ("lo", 32, 14),
    # --- uniform-pipe and split-branch fields (see the matching block in sass_base.sinc) ---
    "upred_neg": ("lo", 27, 1),  # bit 27  — BRA.U predicate negate
    "ubra_tag": ("lo", 32, 2),  # bits 32-33 — branch-displacement tag
    "vi_signed": ("hi", 8, 1),  # bit 72  — VIMNMX .S32 / .U32
    "vi_negb": ("hi", 11, 1),  # bit 75  — VIADDMNMX negate Rb
    "mov64_mod": ("hi", 24, 8),  # bits 88-95 — MOV.64 vs UMOV.64
    "vi_minmax": ("hi", 26, 1),  # bit 90  — VIMNMX/VIADDMNMX MIN vs MAX
    # --- float-pipe operand and modifier fields (see the matching block in sass_base.sinc) ---
    # Float-pipe operand/modifier fields consumed by sass_float.sinc.
    "hf_nega": ("hi", 8, 1),  # bit 72  — negate the A operand
    "hf_absa": ("hi", 9, 1),  # bit 73  — |A|
    "hf_negb": ("lo", 63, 1),  # bit 63  — negate B / sign of a float immediate
    "hf_absb": ("lo", 62, 1),  # bit 62  — |B|
    "hf_absc": ("hi", 10, 1),  # bit 74  — |C|
    "hf_negc": ("hi", 11, 1),  # bit 75  — negate C
    "hf_negc2": ("hi", 20, 1),  # bit 84  — negate C (HFMA2 only)
    "hf_c_raw": ("hi", 0, 8),  # bits 64-71 — raw copy of hi_rs
    "hf_bop": ("hi", 10, 2),  # bits 74-75 — SETP AND/OR/XOR
    "hf_mufu": ("hi", 10, 4),  # bits 74-77 — MUFU sub-op
    "hf_mufud": ("hi", 10, 4),
    "hf_cmp": ("hi", 12, 4),  # bits 76-79 — SETP comparison (4-bit bitmask)
    "hf_cmpf": ("hi", 12, 4),
    "hf_cmpd": ("hi", 12, 4),
    "hf_round": ("hi", 14, 2),  # bits 78-79 — RN/RM/RP/RZ
    "hf_ftz": ("hi", 16, 1),  # bit 80  — .FTZ
    "hf_pd0r": ("hi", 17, 3),  # bits 81-83 — raw copy of hi_pd
    "hf_pd1r": ("hi", 20, 3),  # bits 84-86 — raw copy of hi_pd2
    "hf_psrc": ("hi", 23, 3),  # bits 87-89 — source predicate
    "hf_pneg": ("hi", 26, 1),  # bit 90  — negate the source predicate
    "hf_f2is": ("hi", 8, 1),  # bit 72  — F2I signedness
    "hf_i2fs": ("hi", 10, 1),  # bit 74  — I2F signedness
    "hf_flosh": ("hi", 10, 1),  # bit 74  — FLO .SH
    "hf_cbank": ("lo", 54, 5),  # bits 54-58 — constant-bank index
    "hf_coff": ("lo", 38, 16),  # bits 38-53 — constant-bank byte offset
    "hf_himm0": ("lo", 32, 16),  # bits 32-47 — packed FP16 low half
    "hf_himm1": ("lo", 48, 16),  # bits 48-63 — packed FP16 high half
    "hf_lanea": ("hi", 10, 2),  # bits 74-75 — FP16x2 A-operand lane select
    "hf_laneb": ("lo", 60, 2),  # bits 60-61 — FP16x2 B-operand lane select
    "hf_h2f32": ("hi", 14, 1),  # bit 78  — HADD2 .F32
    "hf_ntz": ("hi", 13, 1),  # bit 77  — F2I .NTZ
    "hf_bf16": ("hi", 12, 1),  # bit 76  — F2FP .BF16
    "hf_f2fp_merge": ("hi", 14, 1),  # bit 78  — F2FP .MERGE_C
    # --- branch, shuffle and vote fields (see the matching block in sass_base.sinc) ---
    "hi_vote_mode": ("hi", 8, 8),  # bits 72-79 — VOTE .ALL (0) / .ANY (1)
    "bmov_bhi": ("lo", 27, 5),  # bits 27-31 — BMOV barrier-index high bits
    "bar_bhi": ("lo", 19, 5),  # bits 19-23 — BSSY/BSYNC barrier-index high bits
    "hi_reconv": ("hi", 9, 1),  # bit 73    — BSSY/BSYNC .RECONVERGENT
    "shfl_mode": ("lo", 58, 2),  # bits 58-59 — SHFL IDX/UP/DOWN/BFLY
    "bra_uneg": ("lo", 30, 1),  # bit 30    — BRA.DIV/.CONV complement lane mask
    # --- memory-pipe fields (see the matching block in sass_base.sinc) ---
    # Volta+ memory family. Hi-half offsets are the instruction bit minus 64.
    "mem_e": ("hi", 8, 1),  # bit 72     — .E extended addressing
    "mem_width": ("hi", 9, 3),  # bits 73-75 — access width selector
    "mem_gur": ("hi", 12, 1),  # bit 76     — global uniform addend (active low)
    "mem_a64": ("hi", 26, 2),  # bits 90-91 — sm_80+ Ra64 global opclass
    "mem_ur": ("hi", 27, 1),  # bit 91     — shared/local uniform base enable
    "mem_ra64": ("hi", 27, 1),  # bit 91     — RED register-pair base
    "mem_scale": ("hi", 14, 2),  # bits 78-79 — shared/local .X4/.X8/.X16
    "red_type": ("hi", 9, 4),  # bits 73-76 — RED operand type
    "red_op": ("hi", 23, 3),  # bits 87-89 — RED operation
    "atoms_type": ("hi", 9, 2),  # bits 73-74 — ATOMS operand type
    "atoms_op": ("hi", 23, 4),  # bits 87-90 — ATOMS operation
    "ldc_mode": ("hi", 14, 2),  # bits 78-79 — LDC .IL / .IS
    "suld_ba": ("hi", 8, 1),  # bit 72     — SULD/SUST .BA
    "suld_trap": ("lo", 59, 2),  # bits 60-59 — surface out-of-bounds mode
    "suld_dim": ("lo", 61, 3),  # bits 63-61 — surface dimensionality
    "ureg_d_hi2": ("lo", 22, 2),  # bits 23-22 — guard above the 6-bit UR dest
    "shfl_mode": ("lo", 58, 2),  # bits 59-58 — SHFL IDX/UP/DOWN/BFLY
    "ldc_off": ("lo", 38, 16),  # bits 53-38 — LDC/ULDC byte offset
    "ldcu_off": ("lo", 37, 17),  # bits 53-37 — LDCU byte offset
    "mem_off24": ("lo", 40, 24),  # bits 63-40 — load/store displacement
    # --- end memory-pipe fields ---
    # --- integer-pipe operand and modifier fields (see the matching block in sass_base.sinc) ---
    "g_neg_ra": ("hi", 8, 1),  # bit 72  — negate Ra
    "g_neg_rb": ("lo", 63, 1),  # bit 63  — negate Rb (register forms)
    "g_neg_rc": ("hi", 11, 1),  # bit 75  — negate Rc
    "g_signed": ("hi", 9, 1),  # bit 73  — signed vs .U32
    "g_isetp_ex": ("hi", 8, 1),  # bit 72  — ISETP .EX
    "g_isetp_bop": ("hi", 10, 2),  # bits 74-75 — .AND/.OR/.XOR
    "g_pacc_raw": ("hi", 23, 3),  # bits 87-89 — trailing predicate operand
    "g_pacc_neg": ("hi", 26, 1),  # bit 90  — negate it
    "g_pacc2_neg": ("hi", 7, 1),  # bit 71  — negate the second carry-in
    "g_pd_raw": ("hi", 17, 3),  # bits 81-83 — predicate destination
    "g_lut": ("hi", 8, 8),  # bits 72-79 — LOP3 truth table
    "g_shf_dir": ("hi", 12, 1),  # bit 76  — SHF .R / .L
    "g_shf_uns": ("hi", 9, 1),  # bit 73  — SHF unsigned
    "g_shf_w32": ("hi", 10, 1),  # bit 74  — SHF 32-bit type
    "g_shf_hi": ("hi", 16, 1),  # bit 80  — SHF .HI
    "g_lea_hi": ("hi", 16, 1),  # bit 80  — LEA .HI
    "g_lea_sx": ("hi", 9, 1),  # bit 73  — LEA .SX32
    "g_lea_x": ("hi", 10, 1),  # bit 74  — LEA .X
    "g_lea_sh": ("hi", 11, 5),  # bits 75-79 — LEA shift amount
    "g_stg_e": ("hi", 8, 1),  # bit 72  — STG .E
    "g_stg_sz": ("hi", 9, 3),  # bits 73-75 — STG access size
    "g_hi_rs_raw": ("hi", 0, 8),  # bits 64-71 — unattached hi_rs twin
    "g_ureg_hi": ("hi", 0, 6),  # bits 64-69 — uniform reg in the hi slot
    "g_plop_lut5": ("hi", 8, 5),  # bits 72-76 — PLOP3 LUT >> 3
    "g_plop_lut2": ("hi", 0, 4),  # bits 64-67 — PLOP3 second LUT
}

# Lower-half scalar fields (32-bit immediates / offsets). These overlay the
# rs2/rs3 byte slots, so if the constructor binds imm32 we leave the default
# 0xFFFF... pattern from rs2/rs3 alone — the immediate gets stamped by the
# explicit constraint path or stays 0xFF...FF (which is what the verifier
# tolerates for "no register here, immediate is RZ-shaped").


def synth_volta(c: Constructor) -> bytes:
    """Build a 16-byte Volta+ instruction (lo64 + hi64) for a constructor.

    Stamps every constraint the constructor's `is` clause pins, plus RZ
    defaults for the rd/rs1/rs2/rs3/hi_rs register slots. Without the hi_rs
    default the hi-side third-source operand would render as R0 (the byte
    is zero) instead of RZ, breaking the operand-count check for every
    constructor that takes a `cbuf_src + hi_rs` triple.
    """
    lo = 0
    # op_full at bits [11:0]
    lo |= c.op_full & 0xFFF
    # Predicate guard — default to PT (7) unconditional unless overridden
    pred_guard = c.constraints.get("pred_guard_raw", 7)
    pred_neg = c.constraints.get("pred_guard_neg", 0)
    lo |= (pred_guard & 0x7) << 12
    lo |= (pred_neg & 0x1) << 15
    # Operand registers default to RZ (0xFF) so semantics are well-defined.
    # If the constructor specifies a register field constraint (rare), honor it.
    lo |= (c.constraints.get("rd", 0xFF) & 0xFF) << 16
    lo |= (c.constraints.get("rs1", 0xFF) & 0xFF) << 24
    lo |= (c.constraints.get("rs2", 0xFF) & 0xFF) << 32
    lo |= (c.constraints.get("rs3", 0xFF) & 0xFF) << 40
    # Apply explicit mod_bit constraints
    for key, val in c.constraints.items():
        if key.startswith("mod_bit"):
            bit = int(key.removeprefix("mod_bit"))
            if val:
                lo |= 1 << bit
            else:
                lo &= ~(1 << bit)
    # mem_offset constraints (signed bits 40-55) — usually =0 for no-offset
    # variants. Apply BEFORE rs3 default would otherwise leak through.
    if "mem_offset" in c.constraints:
        mo = c.constraints["mem_offset"] & 0xFFFF
        lo &= ~(0xFFFF << 40)
        lo |= mo << 40

    hi = 0
    # sm_80/86/89 refuse a word whose control bits set a write or read barrier
    # the operation cannot have: start from no barriers ([115:110] all ones,
    # as in nvcc's idle control word).
    if IDLE_BARRIERS[0]:
        hi |= 0x3F << 46
    # hi_rs default: RZ (0xFF) so the third register slot renders as RZ
    # rather than R0 when not explicitly constrained.
    hi |= (c.constraints.get("hi_rs", 0xFF) & 0xFF) << 0

    # Stamp every other constraint the parser captured.
    for key, val in c.constraints.items():
        # Generated and fix-up fields name their own bit range: pf_<lo>_<hi>
        # (or fx_<lo>_<hi>) covers
        # instruction bits lo..hi of the 128-bit word.
        m = re.fullmatch(r"(?:pf|fx)_(\d+)_(\d+)", key)
        if m:
            b0, b1 = int(m.group(1)), int(m.group(2))
            word = (hi << 64) | lo
            mask = ((1 << (b1 - b0 + 1)) - 1) << b0
            word = (word & ~mask) | ((int(val) << b0) & mask)
            lo, hi = word & 0xFFFFFFFFFFFFFFFF, word >> 64
            continue
        if key in _VOLTA_FIELD_BITS:
            half, off, width = _VOLTA_FIELD_BITS[key]
            mask = (1 << width) - 1
            v = int(val) & mask
            if half == "lo":
                lo &= ~(mask << off)
                lo |= v << off
            else:
                hi &= ~(mask << off)
                hi |= v << off

    return struct.pack("<QQ", lo & 0xFFFFFFFFFFFFFFFF, hi & 0xFFFFFFFFFFFFFFFF)


# Map from pinstr64b token field name -> (bit_offset, width). Lifted from the
# `define token pinstr64b(64)` declaration in sass_pascal_float.sinc. Only
# fields that constructors actually pin to a value need to be listed.
_PASCAL_FIELD_BITS = {
    "pb_moff24": (20, 24),
    "pb_red_type": (20, 3),
    "pb_red_op": (23, 4),
    "pb_red_rsvd": (27, 17),
    "pb_ldc_off": (20, 16),
    "pb_ldc_bank": (36, 5),
    "pb_u_bit": (44, 1),
    "pb_e_bit": (45, 1),
    "pb_cb_off": (20, 14),
    "pb_cb_bank": (34, 5),
}


def synth_pascal(c: Constructor) -> bytes:
    """Build an 8-byte Pascal instruction (instr64) for a constructor.

    Pascal opcode is 16 bits at bits [63:48]; predicate at bits [19:16];
    register operands at bits [15:8] (Rd), [7:0] (Ra), [27:20] (Rb), [46:39] (Rc).
    """
    val = 0
    # 16-bit opcode at top
    val |= (c.op_full & 0xFFFF) << 48
    # Predicate guard PT
    val |= 0x7 << 16
    # Operand fields default to RZ
    val |= (c.constraints.get("rd", 0xFF) & 0xFF) << 8
    val |= (c.constraints.get("ra", 0xFF) & 0xFF) << 0
    val |= (c.constraints.get("rb", 0xFF) & 0xFF) << 20
    val |= (c.constraints.get("rc", 0xFF) & 0xFF) << 39
    # mem_offset for memory ops: keep zero unless explicitly set (signed bits 28-47)
    if "mem_offset" in c.constraints:
        mo = c.constraints["mem_offset"] & 0xFFFFF
        val |= mo << 28
    # Fields of the `pinstr64b` overlay token (sass_pascal_float.sinc). Stamped
    # last so they win over the RZ/PT defaults above, which they overlap.
    for key, v in c.constraints.items():
        if key in _PASCAL_FIELD_BITS:
            off, width = _PASCAL_FIELD_BITS[key]
            mask = (1 << width) - 1
            val &= ~(mask << off)
            val |= (int(v) & mask) << off
    return struct.pack("<Q", val & 0xFFFFFFFFFFFFFFFF)


# Pascal control word: op_top (bits 60-63) must be 0. Whole word zero is fine.
PASCAL_CTRL_WORD = b"\x00" * 8


# ---------------------------------------------------------------------------
# CUDA ELF cubin emitter
# ---------------------------------------------------------------------------
def build_cubin(sm_code: int, text_bytes: bytes) -> bytes:
    """Emit a minimal valid CUDA ELF64 cubin with one .text section."""
    shstrtab = b"\x00.shstrtab\x00.text.kernel0\x00"
    name_shstrtab = 1
    name_text = 1 + len(b".shstrtab\x00")

    text_offset = 64
    shstrtab_offset = text_offset + len(text_bytes)
    sh_offset = shstrtab_offset + len(shstrtab)
    # Align section header table to 8 bytes
    if sh_offset % 8:
        pad = 8 - (sh_offset % 8)
        shstrtab = shstrtab + (b"\x00" * pad)
        sh_offset += pad

    e_ident = b"\x7FELF\x02\x01\x01" + b"\x00" * 9  # ELFCLASS64, LSB, EV_CURRENT
    header = e_ident + struct.pack(
        "<HHIQQQIHHHHHH",
        2,  # e_type = ET_EXEC
        190,  # e_machine = EM_CUDA
        1,  # e_version
        0,  # e_entry
        0,  # e_phoff (no program headers)
        sh_offset,  # e_shoff
        sm_code & 0xFF,  # e_flags = SM code in low byte
        64,  # e_ehsize
        0,  # e_phentsize
        0,  # e_phnum
        64,  # e_shentsize
        3,  # e_shnum
        1,  # e_shstrndx (.shstrtab is section index 1)
    )

    sh0 = b"\x00" * 64

    # ELF64 section header layout: name(I) type(I) flags(Q) addr(Q) offset(Q)
    # size(Q) link(I) info(I) addralign(Q) entsize(Q) — total 64 bytes.
    sh1 = struct.pack(
        "<IIQQQQIIQQ",
        name_shstrtab,
        3,  # SHT_STRTAB
        0,
        0,
        shstrtab_offset,
        len(shstrtab),
        0,
        0,
        1,
        0,
    )
    sh2 = struct.pack(
        "<IIQQQQIIQQ",
        name_text,
        1,  # SHT_PROGBITS
        6,  # SHF_ALLOC | SHF_EXECINSTR
        0,
        text_offset,
        len(text_bytes),
        0,
        0,
        16,
        0,
    )

    return header + text_bytes + shstrtab + sh0 + sh1 + sh2


# ---------------------------------------------------------------------------
# Top-level driver
# ---------------------------------------------------------------------------
def variant_from_slaspec(slaspec: Path) -> str:
    """sass_sm70.slaspec -> sm_70."""
    stem = slaspec.stem  # "sass_sm70"
    return stem.replace("sass_", "").replace("sm", "sm_").replace("__", "_")


IDLE_BARRIERS = [False]
AMPERE_VARIANTS = {"sm_80", "sm_86", "sm_89"}


def build_for_variant(slaspec: Path, out_cubin: Path, out_manifest: Path) -> int:
    variant = variant_from_slaspec(slaspec)
    IDLE_BARRIERS[0] = variant in AMPERE_VARIANTS
    if variant not in SM_CODES:
        print(f"error: unrecognized variant {variant!r}", file=sys.stderr)
        return 2
    sm_code = SM_CODES[variant]
    is_pascal = variant in PASCAL_VARIANTS
    constructors = parse_slaspec(slaspec)
    if not constructors:
        print(f"error: no constructors found via {slaspec}", file=sys.stderr)
        return 2

    text = bytearray()
    manifest: list[dict] = []

    for idx, c in enumerate(constructors):
        if is_pascal:
            # Insert a control word at the start of every 4-instruction chunk
            slot_in_chunk = (len(text) // 8) % 4
            if slot_in_chunk == 0:
                text.extend(PASCAL_CTRL_WORD)
            instr = synth_pascal(c)
        else:
            instr = synth_volta(c)
        manifest.append(
            {
                "address": len(text),
                "expected": c.mnemonic,
                "opcode": f"0x{c.op_full:X}",
                "source": c.source,
                "reg_count": c.reg_operand_count + c.addr64_count,
                "pred_count": c.pred_operand_count,
                "expects_pcode": c.expects_pcode,
                "spot_pcode": c.expected_pcode_op,
            }
        )
        text.extend(instr)

    cubin = build_cubin(sm_code, bytes(text))
    out_cubin.parent.mkdir(parents=True, exist_ok=True)
    out_cubin.write_bytes(cubin)
    out_manifest.write_text(
        json.dumps(
            {"variant": variant, "sm_code": sm_code, "instructions": manifest},
            indent=2,
        )
    )
    print(
        f"{variant}: emitted {len(manifest)} test instructions "
        f"({len(cubin)} bytes) -> {out_cubin}"
    )
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(
            "usage: generate_synth_cubin.py <slaspec> <out_cubin> <out_manifest>",
            file=sys.stderr,
        )
        return 2
    slaspec, out_cubin, out_manifest = (Path(a) for a in argv[1:])
    return build_for_variant(slaspec, out_cubin, out_manifest)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
