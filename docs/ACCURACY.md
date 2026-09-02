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

### Pascal is not in the figure above

sm_60 / sm_61 / sm_62 are served by `sass_pascal_*.sinc`, which the third pass
did not touch -- none of the files it changed are compiled into `sass_sm60`.
The last figure measured for Pascal with a Pascal-capable harness is **90%**,
and it stands unrefreshed: the harness used for the numbers above aligns Pascal
poorly (3,153 of roughly 5,000 instructions fail to match, because `nvdisasm`
omits the scheduling control words Ghidra decodes), so re-running it there
produces a figure that reflects the harness rather than the grammar. Pascal
needs its own measurement before any claim is made about it.

### Why this is not 100%, and will not become 100%

* **ELF relocation operands.** `nvdisasm` prints `MOV R4, 32@lo(flist)`;
  the instruction word holds *zero*, and the symbol lives in a relocation record
  (`readelf -r` confirms one at each site). No grammar can render what is not in
  the encoding. Closing these means teaching the loader to apply or annotate
  relocations -- Java, not SLEIGH.
* **Full-mantissa FP32 immediates** -- libdevice polynomial coefficients
  with non-zero low mantissa bits. Rendering an arbitrary 32-bit float as the
  decimal `nvdisasm` prints needs computation the display section cannot do, and
  a name table would need 2^32 entries. One constructor per observed constant
  would fit the size budget and is deliberately not done: that is a lookup of
  the test set, not a grammar.

The remaining 13 are 3 `VIMNMX.S32` instructions where sm_100 and sm_120 share
one `.sla` via `sass.ldefs` (a language-definition change, not a grammar one),
and 10 in files outside the last pass's scope.

### The `@Px` guard, and why two numbers are quoted

Many instructions carry an execution guard that `nvdisasm`
prints as a leading `@P0` / `@!P0`. **Ghidra cannot render it there.** An operand
placed before the mnemonic in a display list prints as its *symbol name*, not its
value: `:pred_exec "EXIT"` renders the literal text `pred_exec EXIT`, while
`:"EXIT" pred_exec` correctly renders `EXIT @P0`. The guard can only ever appear
in the wrong position, so this grammar models predication in p-code
(`sass_base.sinc`) and does not display it.

The headline figure therefore excludes the guard, and the strict figure
charging it is given alongside.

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
