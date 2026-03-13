# Accuracy

Two different things get measured in this repository and they are easy to
confuse, so they are reported separately.

**Decode rate** is the share of instructions that produce a decode rather than
an unknown opcode. It is a coverage measure. A constructor that renders the
wrong operands, or lifts to the wrong semantics, still decodes -- so a high
decode rate is necessary but nowhere near sufficient.

**Operand agreement** is the share of instructions this grammar renders exactly
as `nvdisasm` renders them. That is the number below.

The distinction is not academic. An earlier revision of this grammar decoded
its corpus with no unknown opcodes
at all, while agreeing with `nvdisasm` on only a minority of instructions -- many
were decoding to demonstrably wrong semantics, invisibly, because nothing
failed.

## Current measurement

A wider cubin corpus, sm_60 through sm_120.

## Method

For each cubin, the same bytes are decoded twice -- once by Ghidra with this
grammar, once by `nvdisasm` -- and the two instruction streams are aligned by
raw instruction bytes, walking both in order. Alignment is deliberately not
done by address: `nvdisasm` restarts addresses per `.text` section while Ghidra
lays sections out consecutively, and on Pascal `nvdisasm` omits the scheduling
control words that Ghidra decodes, so an address-keyed join desynchronises on
any multi-kernel binary.

Instructions Ghidra never reached are excluded from the denominator rather than
counted as failures. `nvdisasm` disassembles a section linearly; Ghidra follows
control flow and correctly stops after a terminator, so trailing padding appears
in one stream and not the other.

Two rendering conventions are normalised before comparison, and neither hides an
operand difference:

- the `.reuse` operand-collector hint, which this grammar does not render (see
  `ctrl_reuse` in `sass_base.sinc` for why);
- branch targets, which `nvdisasm` prints as a label and Ghidra as a resolved
  address.

Pascal is measured against CUDA 11.8's `nvdisasm`; CUDA 13 refuses the
architecture entirely.

## Known gaps

- **Architecture-specific spellings.** One `.sla` is built per slaspec, and
  sm_100/sm_120 print some instructions differently from sm_75/80/90 (`IADD3`
  carry-outs, `VIMNMX.S32`). Where a shared file cannot distinguish them the
  majority spelling is used and the caveat recorded in the file. Separating
  them needs an architecture `@define` in the slaspecs.
- **Tensor and TMA paths** (WGMMA, TCGEN05, UMMA, FP8/FP6/FP4) are grammar-only
  and exercised by no in-tree cubin. They are tagged `needs verification` in the
  `.sinc` files and are not represented in the figures above.

## Reproducing

Decode each corpus cubin with Ghidra and with `nvdisasm`, align on raw bytes,
and classify each instruction as exact / operand-mismatch / mnemonic-mismatch /
unknown / not-reached. The repository's own gates cover the weaker but cheaper
invariants: `tests/test_synth_grammars.py` exercises every constructor,
`tests/test_real_cubin_decode.py` holds a per-cubin unknown budget and an
instruction floor that catches a silent decode halt, and the CI
`test-real-cubins` matrix compiles fresh cubins and asserts against both.
