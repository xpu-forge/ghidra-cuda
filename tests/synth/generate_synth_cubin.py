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
import os
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Architecture metadata — which SM code / format width / pspec each variant uses
# ---------------------------------------------------------------------------
SM_CODES = {
    "sm_60": 0x3C, "sm_61": 0x3D, "sm_62": 0x3E,
    "sm_70": 0x46, "sm_72": 0x48, "sm_75": 0x4B,
    "sm_80": 0x50, "sm_86": 0x56, "sm_89": 0x59,
    "sm_90": 0x5A, "sm_100": 0x64,
}

# SM variants whose grammar uses the 64-bit (Pascal) instruction encoding
PASCAL_VARIANTS = {"sm_60", "sm_61", "sm_62"}


# ---------------------------------------------------------------------------
# Constructor extraction
# ---------------------------------------------------------------------------
@dataclass
class Constructor:
    mnemonic: str               # static prefix expected from the disassembler
    op_full: int                # primary opcode value
    constraints: dict[str, int] = field(default_factory=dict)
    source: str = ""            # "sass_int.sinc:96" — for diagnostics
    reg_operand_count: int = 0  # # of register fields in the `is` clause (rd/rs1/rs2/rs3/ra/rb/rc/hi_rs)
    pred_operand_count: int = 0 # # of predicate fields (hi_pd / pd)
    addr64_count: int = 0       # # of `& addr64` sub-table refs (each renders as "RZ.64")
    expects_pcode: bool = False # body has assignment / call → expect >= 1 p-code op
    expected_pcode_op: str = "" # spot-check: substring expected somewhere in p-code dump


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
_DYNAMIC_TAIL_RE = re.compile(r'\^[A-Za-z_]\w*$')

# Field references in the `is` clause that bind a register operand. We count
# `& field` occurrences to know how many register names should appear in the
# disassembled text. Sub-table refs like `addr64` and `cbuf_src` aren't
# registers themselves but expand to register-bearing forms (`RZ.64`, etc).
_REG_FIELDS = ("rd", "rs1", "rs2", "rs3", "ra", "rb", "rc", "hi_rs")
_PRED_FIELDS = ("hi_pd", "pd")
_FIELD_REF_RE = re.compile(r"&\s*(\w+)\b")

# Spot-check map: expected p-code op string (Ghidra's op-name form) for known
# instructions. Verifier searches the dumped p-code for this substring as a
# sanity check that the semantic body actually fired. Empty string = no check.
_SPOT_CHECKS = {
    "MOV":   "COPY",
    "IADD3": "INT_ADD",
    "IADD":  "INT_ADD",
    "IADD32I": "INT_ADD",
    "IMUL":  "INT_MULT",
    "IMAD":  "INT_ADD",       # IMAD compiles to MULT + ADD; ADD is enough
    "FADD":  "FLOAT_ADD",
    "FMUL":  "FLOAT_MULT",
    "FFMA":  "FLOAT_ADD",
    "DADD":  "FLOAT_ADD",
    "DMUL":  "FLOAT_MULT",
    "DFMA":  "FLOAT_ADD",
    "LDG":   "LOAD",
    "STG":   "STORE",
    "LDS":   "LOAD",
    "STS":   "STORE",
    "LDC":   "LOAD",
    "LDL":   "LOAD",
    "STL":   "STORE",
    "BRA":   "BRANCH",
    "EXIT":  "RETURN",
    "RET":   "RETURN",
    "POPC":  "POPCOUNT",
    "SHL":   "INT_LEFT",
    "SHR":   "INT_SRIGHT",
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
    a goto, a return, or a pcodeop call should produce >= 1 p-code op.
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
    # Look for assignment, goto, return, call, or a function-style pcodeop call
    return bool(
        re.search(r"=|goto|return\b|call\b|\b\w+\s*\(", cleaned)
    )


def parse_sinc(sinc_path: Path) -> list[Constructor]:
    """Walk a .sinc file and return all constructors that bind a concrete opcode."""
    text = sinc_path.read_text()
    out: list[Constructor] = []
    for header_match in _CTOR_FULL_RE.finditer(text):
        head = header_match.group("head")
        is_clause = header_match.group("is_clause")
        body = header_match.group("body") or ""
        constraints = {
            k: int(v, 16) if v.startswith("0x") else int(v)
            for k, v in _CONSTRAINT_RE.findall(is_clause)
        }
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
    """Resolve the slaspec to its included .sinc files and parse each."""
    text = slaspec_path.read_text()
    sinc_paths = [
        slaspec_path.parent / inc for inc in _INCLUDE_RE.findall(text)
    ]
    constructors: list[Constructor] = []
    for sp in sinc_paths:
        if not sp.exists():
            print(f"warning: included file not found: {sp}", file=sys.stderr)
            continue
        constructors.extend(parse_sinc(sp))
    return constructors


# ---------------------------------------------------------------------------
# Instruction synthesis
# ---------------------------------------------------------------------------
def synth_volta(c: Constructor) -> bytes:
    """Build a 16-byte Volta+ instruction (lo64 + hi64) for a constructor."""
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
    # cbuf_bank (bits 46-50) for cbuf-source variants
    if "cbuf_bank" in c.constraints:
        cb = c.constraints["cbuf_bank"] & 0x1F
        lo &= ~(0x1F << 46)
        lo |= cb << 46
    # mem_offset constraints (signed bits 48-63) — usually =0 for no-offset variants
    if "mem_offset" in c.constraints:
        mo = c.constraints["mem_offset"] & 0xFFFF
        lo &= ~(0xFFFF << 48)
        lo |= mo << 48

    hi = 0
    # hi_cmp at bits 12-14
    if "hi_cmp" in c.constraints:
        hi |= (c.constraints["hi_cmp"] & 0x7) << 12
    # hi_sr_idx at bits 8-15
    if "hi_sr_idx" in c.constraints:
        hi |= (c.constraints["hi_sr_idx"] & 0xFF) << 8
    # hi_pd at bits 17-19
    if "hi_pd" in c.constraints:
        hi |= (c.constraints["hi_pd"] & 0x7) << 17
    return struct.pack("<QQ", lo & 0xFFFFFFFFFFFFFFFF, hi & 0xFFFFFFFFFFFFFFFF)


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
        2,                      # e_type = ET_EXEC
        190,                    # e_machine = EM_CUDA
        1,                      # e_version
        0,                      # e_entry
        0,                      # e_phoff (no program headers)
        sh_offset,              # e_shoff
        sm_code & 0xFF,         # e_flags = SM code in low byte
        64,                     # e_ehsize
        0,                      # e_phentsize
        0,                      # e_phnum
        64,                     # e_shentsize
        3,                      # e_shnum
        1,                      # e_shstrndx (.shstrtab is section index 1)
    )

    sh0 = b"\x00" * 64

    # ELF64 section header layout: name(I) type(I) flags(Q) addr(Q) offset(Q)
    # size(Q) link(I) info(I) addralign(Q) entsize(Q) — total 64 bytes.
    sh1 = struct.pack(
        "<IIQQQQIIQQ",
        name_shstrtab,
        3,                      # SHT_STRTAB
        0, 0,
        shstrtab_offset,
        len(shstrtab),
        0, 0, 1, 0,
    )
    sh2 = struct.pack(
        "<IIQQQQIIQQ",
        name_text,
        1,                      # SHT_PROGBITS
        6,                      # SHF_ALLOC | SHF_EXECINSTR
        0,
        text_offset,
        len(text_bytes),
        0, 0, 16, 0,
    )

    return header + text_bytes + shstrtab + sh0 + sh1 + sh2


# ---------------------------------------------------------------------------
# Top-level driver
# ---------------------------------------------------------------------------
def variant_from_slaspec(slaspec: Path) -> str:
    """sass_sm70.slaspec -> sm_70."""
    stem = slaspec.stem  # "sass_sm70"
    return stem.replace("sass_", "").replace("sm", "sm_").replace("__", "_")


def build_for_variant(slaspec: Path, out_cubin: Path, out_manifest: Path) -> int:
    variant = variant_from_slaspec(slaspec)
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
