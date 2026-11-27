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
at all, while agreeing with `nvdisasm` on only a minority of instructions --
many were decoding to demonstrably wrong semantics, invisibly, because
nothing failed.

## Current measurement

18,640 instructions (9,778 distinct instruction words) from 179 Volta-and-later
cubins: the nine test kernels in `test/cuda/`, compiled for every architecture
from sm_70 to sm_121 with several CUDA releases (the committed ones are in
`test/cubins/` and `test/cuda/`). Each distinct word is decoded on its own by the
compiled grammar and by `nvdisasm --binary` from CUDA 12.9, with
`tools/probe/gcheck.py`; the instruction columns weight each word by how often
it occurs. The two renderings are compared as text after dropping the leading
`@Px` guard (see below) and normalising the spelling of hex numbers.

| arch | cubins | instructions | distinct words | text-identical | float immediate as bits | defects |
|---|---:|---:|---:|---:|---:|---:|
| sm_70 | 10 | 1,008 | 836 | 97.12% | 2.88% | 0 |
| sm_72 | 10 | 992 | 825 | 97.08% | 2.92% | 0 |
| sm_75 | 31 | 3,232 | 1,408 | 96.75% | 3.25% | 0 |
| sm_80 | 20 | 2,000 | 814 | 95.70% | 4.30% | 0 |
| sm_86 | 18 | 1,936 | 796 | 96.80% | 3.20% | 0 |
| sm_89 | 18 | 1,936 | 796 | 96.80% | 3.20% | 0 |
| sm_90 | 24 | 2,584 | 1,011 | 97.21% | 2.79% | 0 |
| sm_100 | 17 | 1,672 | 979 | 97.19% | 2.81% | 0 |
| sm_103 | 10 | 1,136 | 775 | 96.30% | 3.70% | 0 |
| sm_120 | 12 | 1,192 | 772 | 95.72% | 4.28% | 0 |
| sm_121¹ | 9 | 952 | 766 | 95.27% | 4.73% | 0 |
| **Volta+** | **179** | **18,640** | **9,778** | **96.62%** | **3.38%** | **0** |

Percentages are of instructions. **All 18,640 instructions decode, and none
renders wrongly: 96.62% render text-identically to `nvdisasm`, and the other
3.38% differ only in how a floating-point immediate is spelled.** "Text-identical" also counts 362 words (sm_75, sm_80, sm_86,
sm_89) whose text is identical but where Ghidra splits one printed operand into
two. "Float immediate as bits" is a floating-point immediate that `nvdisasm`
prints in decimal and SLEIGH can only print as its bit pattern; the value is the
same. sm_86 and sm_89 are identical because `nvcc` emits the same code for both.
sm_110 is not measured: CUDA 12.9's `nvdisasm` predates it.

¹ Decoded with the sm_120 language, as the loader does.

Counts quoted in the grammar's comments come from the
corpus of the day each was written. They record why a decision was
made and are not re-measured here.

## Beyond the corpus: measuring the declared encoding space

The corpus measurement is made on compiler output. That is the right corpus for
"will this grammar read the binaries people actually hand it" and the wrong one
for "is this grammar correct". Compiler output visits one opcode per instruction
it needed and, within that opcode, only the operand and modifier shapes `ptxas`
happens to emit, so it reaches only a fraction of the constructors the grammar
declares.

So the grammar is also driven with words no compiler produced.

### Method

`nvdisasm --binary SM80 words.bin` decodes raw instruction words with no ELF
container around them, which makes it an oracle over arbitrary 128-bit words
rather than only over cubins. Every word goes through it and through the
compiled `.sla` loaded into a real Ghidra (`analyzeHeadless`, one
`PseudoDisassembler` call per 16-byte slot so a word Ghidra cannot decode cannot
halt the rest of the run), and the two renderings are compared under the same
three normalisations the corpus harness uses and no others.

`nvdisasm` emits no disassembly at all when its input holds a word it rejects,
but it names every offending address on stderr. A batch is therefore run, each
rejected word is replaced in place by a filler word that architecture accepts
(replaced, not removed, so surviving words keep their addresses -- and because a
word one generation accepts another rejects, the filler is per-architecture),
and the batch re-run until it is accepted. Words split into two populations that
are scored on their own terms:

* the oracle decoded it -- Ghidra must render it character-for-character
  identically;
* the oracle rejected it -- Ghidra must **not** name an instruction. Naming a
  wrong instruction for an invalid word is worse than decoding nothing.

A third, small outcome exists and is excluded from both: `nvdisasm` accepts a
word with no diagnostic and then renders nothing for it. The oracle has no
opinion there, so neither does the measurement.

Words are chosen four ways, in increasing distance from compiler output:

| population | how the word is built |
|---|---|
| `ctor-*` | for each of the grammar's own constructors, a word satisfying that constructor's pattern and the pattern of every link in the chain that reaches it; the bits no constraint pins are left canonical (`canon`), or randomised over the operand slots (`operand`), the modifier bits (`modifier`), or everything (`fuzz`) |
| `mutate` | a real corpus word with 1-4 random bit flips |
| `opsweep` | every one of the 4,096 values of `op_full` (bits 0-11), canonical elsewhere and randomised elsewhere |
| `random` | a uniformly random 128-bit word |

### What the wrong decodes are

Where both disassemblers decode a word and the renderings differ, the
difference is an operand value, a modifier suffix, a floating-point immediate,
a field value `nvdisasm` names as invalid (`.INVALID6`, `.???0`), the operand
count, or the mnemonic.

Two of those classes are structural rather than unfixed:

* **Floating-point immediates.** `nvdisasm` prints the decimal value of a 16-,
  32- or 64-bit float held in the instruction word; the grammar prints the hex.
  Rendering an arbitrary float as decimal needs arithmetic the SLEIGH display
  section cannot do, and a name table would need 2^16 entries for the FP16 case
  alone -- far past the `.sla` budget. This is the same limitation the corpus
  measurement records, at the far larger scale a random sweep produces.
* **Fields `nvdisasm` marks invalid.** For an undefined value of a modifier
  field, `nvdisasm` prints a placeholder (`FMUL.INVALID0`, `I2F.???0`). The
  grammar prints nothing. Matching that spelling would mean asserting an
  encoding this project has no evidence for, so it is left as a disagreement.

The rest are real, unfixed gaps: modifier bits no constructor reads, operand
forms no corpus cubin uses, and opcodes where the grammar names a different
instruction from the oracle.

### Naming an instruction for a word the oracle rejects

Some oracle-rejected words still produce a decode in Ghidra. How many is a
property of how the populations were chosen, so it has to be read per
population: few uniformly random words do, and almost every `ctor-fuzz` word --
words deliberately built to satisfy a constructor's pattern while every
unpinned bit is randomised -- does.

That is the honest shape of the problem. A SLEIGH constructor matches on the
bits its pattern names and ignores the rest, so every reserved bit a constructor
does not pin is a bit on which this grammar is more permissive than the
hardware. Pinning them all is not a small edit: the largest `.sla` files sit
close to Ghidra's 16 MiB uncompressed cap (sm_80 at 15.40 MiB), and a range
constraint in an instruction constructor costs roughly 5 KB. The measurement
is recorded here rather than closed.

### Defects this pass fixed

Each was established by driving the field through `nvdisasm --binary` and
reading the rendering back, not inferred from a cubin. None of them changes a
single decode on the corpus -- verified word-for-word against the pre-change
grammar -- which is exactly why the corpus never caught them.

| defect | evidence | scope |
|---|---|---|
| The ALU-pipe constant operand `c[b][off]` read bits [53:38] as a byte offset. Bits [39:38] are not part of it: the offset is the 14-bit word index at [53:40] times four. | Driving [39:38] through all four values leaves `nvdisasm`'s printed offset unchanged at `c[0x0][0x3fc]`; walking [53:40] steps it `0x0, 0x4, 0x8, 0xc`. The LDC/ULDC constant operand *is* byte-granular under the same probe, so `ldc_off` keeps its low bits. | every ALU and float constructor taking a constant-bank source |
| `cx[URn][off]` -- the form that takes the constant bank from a uniform register -- was not decoded at all; those words rendered as `c[0x0][off]`. | Bit 91 flips `c[0x0][0x3fc]` to `cx[URZ][0x3fc]` and back on ISETP, SHF, IADD3 and DMUL. | `cbuf_src` |
| `.FTZ` was printed after the rounding mode. `nvdisasm` prints it before. | Bits 80 and 78 set together give `FADD.FTZ.RM`, and `F2F.FTZ.F64.F16.RM`. No corpus cubin carries a rounded-and-flushed FADD/FMUL/FFMA. | FADD, FMUL, FFMA, F2F |
| `.SAT` (bit 77) was not decoded on the FP32 pipe. | Bit 77 gives `FADD.SAT` and `FFMA.SAT`; it changes nothing on FMNMX and FSEL, which is why those move to the FTZ-only table. | FADD, FMUL, FFMA |
| `SHF`/`USHF` `.W` (bit 75) was not decoded. | `SHF.L.W.S64` with bit 75 set. | 44 SHF/USHF constructors |
| `LOP3.LUT` `.PAND` (bit 80) was not decoded. | `LOP3.LUT.PAND` with bit 80 set. | 20 LOP3 constructors |
| `MUFU` `.F16` (bit 73) was not decoded. | `MUFU.COS.F16` with bit 73 set. | 30 MUFU constructors |
| `FLO`, `IMAD.WIDE` and `IMAD.HI` dropped the carry-out / result predicate operand. | Bits [83:81] print as an extra operand for every value but 7, which is PT and prints as nothing. | FLO, IMAD.WIDE, IMAD.HI |
| `LDG` dropped three fields entirely: the L2 policy at [69:68], the eviction priority at [86:84], and the trailing source predicate at [67:64]. | Each field driven through every value: `.LTC64B/.LTC128B/.LTC256B`; `.EF/-/.EL/.LU/.EU/.NA/.INVALID6/.INVALID7`; and a trailing predicate whose low three bits are the one's complement of the index with bit 3 the negate flag. | 14 LDG constructors |

### Open disagreements

Recorded, not closed, because closing them would mean inventing an encoding or
spending `.sla` budget that does not exist:

* **`LDS.U` / `LDS` shared-address forms.** With an RZ base and an immediate
  address, `nvdisasm` prints neither the `.U` at bit 76 nor the `.X4`/`.X8`
  scale at [79:78]; with a register base it prints both, and this grammar
  renders the corpus's register-base `LDS.U` and `.X4`/`.X8` forms right. The
  condition under which the suffixes are suppressed is not established, so
  nothing was changed.
* **`SULD`/`SUST` scope**: `nvdisasm` renders `.EF` where this grammar renders
  `.CTA` on the same word. Which field each reads is not established.
* **`ATOMS` shared-address scale**, same shape as the `LDS` case.
* **`TEX` / `TLD` / `FOOTPRINT` modifier order** differs from `nvdisasm`'s on
  words with several modifiers set at once.
* **`STG` and the shared/local families** were not given the eviction, L2 and
  predicate fields that `LDG` now has; the fields are visible in the same
  probes, but the store-side operand order was not established.
* **The FP16x2 family** (`HADD2` / `HMUL2` / `HFMA2`) carries the same `.SAT` at
  bit 77 that `FADD` now decodes, and `MUFU.*.F16` takes a `.H0`/`.H1` half
  selector on its source that this grammar does not render. Both are visible in
  the probes; neither was changed, because the FP16 family also needs the
  immediate rendering above and would be measured against a moving target.
* Words where the two disassemblers name **different mnemonics**. These are
  individually unresolved and are the most interesting residue in the sweep.

### Reproducing

The harness lives outside the repository (it needs a local Ghidra install, a
CUDA 11.8 `nvdisasm` for Pascal, a CUDA 12.6 one for Volta, and CUDA 13 for
Turing and later, since no single release accepts every architecture). What it
does is fully described above: generate words, run both disassemblers, compare
under the three normalisations, and ask Ghidra which constructors it used.

### Pascal is not in the figure above

sm_60 / sm_61 / sm_62 are served by `sass_pascal_*.sinc`, which the third pass
did not touch -- none of the files it changed are compiled into `sass_sm60`.
The last figure measured for Pascal with a Pascal-capable harness is **90%**,
and it stands unrefreshed: the harness used for the numbers above aligns Pascal
poorly (3,153 of roughly 5,000 instructions fail to match, because `nvdisasm`
omits the scheduling control words Ghidra decodes), so re-running it there
produces a figure that reflects the harness rather than the grammar. Pascal
needs its own measurement before any claim is made about it.

The encoding-space pass above gives Pascal one, on a harness that does not have
the alignment problem: each distinct instruction word from the Pascal corpus is
decoded on its own rather than as part of a stream. On those words the grammar
agrees with `nvdisasm` on **82.7% (sm_60), 81.0% (sm_61) and 78.4% (sm_62)**.
That is a per-distinct-word figure, not the per-instruction-occurrence figure
quoted for Volta+ above, so the two are not directly comparable -- but it is
measured, which "90%, unrefreshed" was not.

### What the corpus figure leaves out

* **ELF relocation operands.** `nvdisasm` prints `MOV R4, 32@lo(flist)`; the
  instruction word holds *zero*, and the symbol lives in a relocation record
  (`readelf -r` confirms one at each site). Decoded one word at a time, both
  disassemblers see the zero and agree, so the figure above does not exercise
  them; the corpus has 13. No grammar can render what is not in the encoding.
  Closing these means teaching the loader to apply or annotate relocations --
  Java, not SLEIGH.
* **Full-mantissa FP32 immediates.** Rendering an arbitrary 32-bit float as the
  decimal `nvdisasm` prints needs computation the display section cannot do, and
  a name table would need 2^32 entries. One constructor per observed constant
  would fit the size budget and is deliberately not done: that is a lookup of
  the test set, not a grammar. These are the "float immediate as bits" column.

### The `@Px` guard, and why two numbers are quoted

11.3% of instructions (2,106 of 18,640) carry an execution guard that `nvdisasm`
prints as a leading `@P0` / `@!P0`. **Ghidra cannot render it there.** An operand
placed before the mnemonic in a display list prints as its *symbol name*, not its
value: `:pred_exec "EXIT"` renders the literal text `pred_exec EXIT`, while
`:"EXIT" pred_exec` correctly renders `EXIT @P0`. The guard can only ever appear
in the wrong position, so this grammar models predication in p-code
(`sass_base.sinc`) and does not display it.

The headline figure therefore excludes the guard. Charging it, the strict figure
is **88.7%**, which is also the ceiling for any Ghidra SLEIGH grammar on this
corpus.

## Blackwell: the probe-derived generated layer

sm_100, sm_101, sm_103 and sm_120 each carry a generated layer
(`sass_gen_sm<arch>.sinc`) derived by black-box probing of `nvdisasm --binary`
from CUDA 12.9 (see PROVENANCE.md and `tools/probe/README.md`). Hand-written
root constructors the layer renders at least as well are compiled out for that
architecture with `@ifndef GEN_SM<arch>`. sm_121 uses the sm_120 grammar:
`nvdisasm` renders every probed word the same under both (the 19,689 seed
words of the two architectures it decodes, and 20,000 random words, of which
523 decode). Volta
through Hopper and Pascal are unaffected: their rendering is identical to the
unmodified grammar on 72,629 seed words.

Measured against `nvdisasm` 12.9 on the probe words (up to sixteen per form)
and on the real cubins in `test/cubins`. "Exact or equivalent" counts a float
immediate shown as its IEEE bit pattern (SLEIGH cannot print floating point)
and an exact text whose Ghidra operand count differs.

| language | probe words | hand-written alone | with generated layer | real-cubin words | .sla (inflated) |
|---|---:|---:|---:|---:|---:|
| sm_100 | 9,490 | 21.13% | **99.53%** (99.82%) | 288 -> **296 of 296** | 6.69 MiB |
| sm_101 | 9,089 | 21.31% | **99.33%** (99.76%) | (no cubins) | 6.12 MiB |
| sm_103 | 9,562 | 20.77% | **99.31%** (99.76%) | (no cubins) | 6.20 MiB |
| sm_120 | 9,404 | 20.64% | **99.17%** (99.54%) | (no cubins) | 7.09 MiB |
| sm_121 (sm_120 grammar) | 9,381 | 20.68% | **99.20%** (99.62%) | (no cubins) | (sm_120's) |

The figure in brackets also counts the branch and call words whose target is
negative only because the probe places them at address 0: with `nvdisasm`
and Ghidra both loading the words at 0x400000000000000, every one of them
(28, 39, 43, 35 and 39 words) renders the same. A real program cannot branch
below its own image.

The grammar also generalises beyond the probe words: on words one or two
operand bits away from them (about 26,000 per language that `nvdisasm`
accepts, none of them used to build the grammar) it renders 99.25% (sm_100),
99.12% (sm_101), 99.00% (sm_103), 99.02% (sm_120) and 99.08% (sm_121) the
same, most of the rest again negative branch targets.

Semantics are checked by evaluation (`tools/probe/pcode_check.py`): on every
probe and cubin word the hand-written grammar renders exactly, the installed
grammar's p-code is run against the hand-written p-code on the same random
machine states. No word acts differently on any of the five languages, and
none produces unimplemented p-code. Where the generated layer would give such
a word a generic `sass_<OP>` body, the form carries a copy restricted to the
hand-written root's pattern with the root's own p-code, unless that copy costs
an exactly rendered word or the `.sla` budget. Generic bodies remain on 174
(sm_100), 92 (sm_101), 121 (sm_103), 97 (sm_120) and 98 (sm_121) of the words
the hand-written grammar renders exactly with a real body, mostly memory
forms (`LDG`, `LDC`, `STS`, `STL`) whose hand-written root also renders some
of the form's words wrong (a `desc[UR63]` operand printed as `URZ`, for one),
and `IMAD` forms whose hand-written root alone is about 14.5 MiB of `.sla`.

What remains of the text, by cause:

* `desc[UR63]` memory operands decoded by the hand-written `LD`/`ST` roots,
  which print `URZ` (the Blackwell uniform register field is 8 bits wide; the
  hand-written one is 6);
* forms whose model does not verify on every field combination (wide
  `LDG`/`STG` `.256`, `LDGSTS`, `SULD`/`SUST`, `UTCHMMA`, some `HFMA2`
  and `I2F.F64.S64` forms): their words decode as nothing;
* opcode slots `nvdisasm` accepts but prints with no mnemonic (44 12-bit
  opcodes on sm_100, 28 on sm_101, 41 on sm_103, 37 on sm_120): black-box
  probing has nothing to name them with; they are not among the probe words.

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

The headline table cannot be reproduced from the repository alone. Only part
of its 179-cubin corpus is committed (the cubins in `test/cubins/` and
`test/cuda/`; none of them is for sm_103, sm_120 or sm_121), and the comparison
needs a local `nvdisasm`. `test/cuda/compile_all.sh` rebuilds the kernels for
each architecture. The method is:

Decode each corpus cubin with Ghidra and with `nvdisasm`, align on raw bytes,
and classify each instruction as exact / operand-mismatch / mnemonic-mismatch /
unknown / not-reached. The repository's own gates cover the weaker but cheaper
invariants: `tests/test_synth_grammars.py` exercises every constructor,
`tests/test_real_cubin_decode.py` holds a per-cubin unknown budget and an
instruction floor that catches a silent decode halt, and the CI
`test-real-cubins` matrix compiles fresh cubins and asserts against both.

## Probe-derived constructors (`sass_gen_sm*.sinc`)

`tools/probe` generates constructors from black-box probing of `nvdisasm`
(see `tools/probe/README.md`). A generated constructor replaces a hand-written
root only where it renders at least as many observed words exactly. Figures are
against CUDA 12.6 `nvdisasm`, one word at a time.

| Language | Probe words exact | Distinct corpus words correct (before → after³) | `.sla` |
|---|---|---|---|
| sm_50 (`sass_sm50`) | 94.6% exact, plus 5.4% float-equivalent¹: all 8,162 | no Maxwell corpus⁴ | 9.72 MiB |
| sm_52 / sm_53 (`sass_sm52`) | 94.3% exact, plus 5.7% float-equivalent¹: all 8,713 (the same on sm_53's words) | no Maxwell corpus⁴ | 10.02 MiB |
| sm_60 | 93.9% exact, plus 6.1% float-equivalent¹: all 8,287 | 97.63% → 100.00% (465 words; one counts its operands differently⁵) | 12.89 MiB |
| sm_61 / sm_62 (`sass_sm61`) | 94.0% exact, plus 6.0% float-equivalent¹: all 8,316 (the same on sm_62's words) | sm_61: 97.10% → 100.00% (310 words) | 12.91 MiB |
| sm_70 | 93.12% exact, plus 6.88% float-equivalent¹ (0 of 9,234 wrong) | 97.44% → 100.00% (39 words) | 2.74 MiB |
| sm_72 | 93.43% exact, plus 6.57% float-equivalent¹ (0 of 9,666 wrong) | 97.44% → 100.00% (39 words) | 2.96 MiB |
| sm_75 | 96.25% exact, plus 3.74% float-equivalent¹ and 2 words whose operands Ghidra splits differently² (0 of 17,357 wrong) | 96.30% → 100.00% (324 words) | 6.19 MiB |
| sm_80 | 93.42% exact, plus 4.72% float-equivalent¹ (325 of 17,467 not exact: 211 undecoded, 94 with Ghidra's operand split differing, 20 wrong⁶) | not re-measured on the current corpus | 15.40 MiB |
| sm_90 | 93.70% exact, plus 6.15% float-equivalent¹ and 32 words whose operands Ghidra splits differently² (none of 22,182 wrong or undecoded) | 96.37% → 100% (827 words) | 9.06 MiB |

¹ SLEIGH cannot print floating-point immediates, so the generated layer shows
the IEEE bit pattern. A word counts as float-equivalent only when that pattern
encodes exactly the value `nvdisasm` prints.

² The rendered text is identical; Ghidra's operand list has a different
number of entries from the comma-separated operands `nvdisasm` prints.

The sm_70, sm_72 and sm_75 probe words include the graphics-only instruction
forms as well as the compute ones. On the same words the hand-written grammar
alone renders 37.17% (sm_70), 36.36% (sm_72) and 31.08% (sm_75) correctly,
most of the rest decoding to nothing. The figures above were measured on the
grammar as installed in `data/languages/`.

The generated constructors' p-code is checked against the hand-written
grammar's (see `tools/probe/README.md`): on every probe or corpus word that
both languages render exactly, the two are run on the same random machine
states and must leave the same registers, memory, branches and user
operations behind. As installed, no such word acts differently: on sm_70
1,904 words have the same p-code and 1,019 equivalent p-code, on sm_72 1,958
and 1,041, on sm_75 3,212 and 1,851. Where a generated form would only have
generic semantics (a `sass_<mnemonic>` user operation over its operands) on
words a hand-written root renders exactly, it carries the root's own p-code
on those words. 42, 42 and 54 such words remain generic: `TEX`, `PLOP3`,
`DSETP` and (sm_75) uniform-address `LD`/`ST`, whose hand-written roots render
other words of the same form wrongly (`RZ` for nvdisasm's `???255`, the wrong
`PLOP3` lookup tables, a double immediate shown as its raw field), differing
only in an operand value, so their p-code is not taken for the form. The
corpus `memcpy` kernels decompile to the same C as with the hand-written
grammar alone, and no corpus cubin reaches unimplemented p-code.

sm_72 has its own language, `sass_sm72`, rather than sharing `sass_sm70`.
`nvdisasm` accepts words for SM72 that it refuses for SM70 (`I2I`, `I2IP`,
`IMAD.HI`, `IMNMX` and the `IMMA.8816` integer shapes), so a single grammar
would either reject valid sm_72 instructions or name instructions for sm_70
words that `nvdisasm` rejects. Of the 8,677 distinct compute-instruction probe words of the two
architectures, 412 are accepted only for SM72 and none only for SM70; the
two renderings differ on one more word.

The sm_90 probe words include the graphics-only instruction forms as well as
the compute ones. On the same words the hand-written grammar alone renders
24.41% correctly, most of the rest decoding to nothing. The generated layer
also replaces the hand-written `IMAD` roots (the hand-written sm_90 `.sla` is
15.74 MiB). Every probe word and every corpus word is rendered correctly. The figures above were
measured on the grammar as installed in `data/languages/`.

A generated constructor takes the p-code of the hand-written constructors only
when every hand-written root its words reach has the same body; where they
differ (one generated `ISETP` form covers every comparison), the form is split
by the modifier group that separates them, and a form still left generic gets
copies restricted to each hand-written root that renders its words exactly,
carrying that root's own p-code, as far as the `.sla` budget allows.
`tools/probe/pcode_check.py` runs the installed and the hand-written p-code of
every corpus word both grammars render exactly on the same random machine
states: of the 797 such words with real hand-written p-code, 783 act the same
and none differently; 14 still have a generic user operation (`BSSY` 11, `LDC`
3).

On sm_80, the p-code of every seed and corpus word that both grammars render
exactly was compared with the hand-written grammar's by running both on the
same random machine states (`tools/probe/pcode_check.py`): none gives
different p-code, and some get a generic user operation where the hand-written
grammar has real p-code (`STS`, `IMAD`, `PLOP3`, `TEX`, `HFMA2`, `DSETP`).
Every word of the sm_80 cubins decodes, and none to unimplemented p-code.

⁶ The hand-written `ATOMG.E.EXCH` root (opcode 0x9A8) is kept because the
cubins use it and no generated form decodes it; it also takes 20 seed words
of other `ATOMG` operations with a uniform-register address, which it prints
as an exchange, as the hand-written grammar alone does.

³ "Before" is the hand-written grammar alone. The second corpus used earlier
(28 sm_60/61/62 cubins outside the repository) was not re-measured.

⁴ No Maxwell cubins are in the corpus, and CUDA 13 can no longer build them,
so Maxwell is measured on probe words only.

⁵ `exact_text_operand_count_differs`: the text is exact and Ghidra splits the
operands differently.

**Semantics.** Every copied p-code body and every precise template is checked
by running it against the hand-written grammar's body on random machine states
(`tools/probe/pascal/pcodeeval.py`), over every probe and corpus word both grammars
render exactly. On those words none of the four languages gives a body that
behaves differently from the hand-written one. Where the merged language gives
the generic data-flow body instead, the counts are sm_60 and sm_61 29, sm_50
19 and sm_52 27: `DFMA` (16, whose copied body acts differently on random words
of its forms), `STS [RZ]` (8), `F2I` with a 64-bit source (3) and `ISETP` (2).

The last semantic pass also runs random words of every probed form
(`$PROBE_WORK/seeds/semwords_sm<arch>.jsonl`, never scored; about 8,600 per
language, of which the hand-written grammar renders about 290 exactly enough
to compare). A form whose body is right for some values of a modifier group is
split by that group once; whatever still acts differently gets the generic body,
and a build that keeps such a body is refused. On those words no language has
a body that acts differently (the build before this check had 10, 10, 8 and 23:
`I2F`, `FSETP`, `ISET`, `DFMA` and others). Builds are reproducible: sample
words are seeded from a checksum of the form's tag and the build scripts run
with a fixed string hash; two sm_50 builds are identical byte for byte.

The hand-written `ISETP.*.U32` roots and the `I2I` roots now decode only words
without `.X`, a byte select or `.CC`, which they ignored; those words go to
the generated forms.

Hand-written roots that a generated copy shadows on every word they match are
compiled out for that language (`$PROBE_WORK/guard_sm<arch>.txt`, read by
`install.py`).

**Random encodings.** On about 14,000 random encodings per language (every
instruction class, operands and modifiers drawn at random, kept when `nvdisasm`
accepts them) the languages render 93.7% (sm_60), 93.8% (sm_61), 95.0% (sm_50)
and 93.2% (sm_52) of the words as `nvdisasm` does. The rest are mostly forms
the probe seeds never reached (texture instructions, condition-code operands on
branches, `LEA` with an immediate). `sass_gen_sm<arch>_x.sinc` adds
constructors for instruction forms the generated layer does not render; each
was checked word by word against `nvdisasm`, and they carry data-flow p-code
only. `install.py` keeps that layer and its fields when it reinstalls the
generated one.

The corpus cubins decode with no unimplemented p-code (391 sm_60 and 514 sm_61
instructions).

**Control words.** On sm_5x/6x every fourth word is a control word. The old
rule recognised one by its top four bits being zero, which `FADD32I` and
`LOP32I` share, and missed control words whose top bits are not zero. A control
word now marks the three words it schedules as instruction slots and the word
32 bytes on as the next control word (the `islot` and `cslot` context in
`sass_pascal_base.sinc`). A known control slot decodes as a control word
whatever its bits, generated forms whose top four bits are zero decode only in
a known instruction slot, and unmarked words keep the old rule. In the two
corpus cubins every control-word slot (98 and 131) decodes as a control word
and no instruction slot does.

Maxwell uses Pascal's hand-written grammar the same way as Pascal: a
hand-written root is kept or replaced by what it renders on Maxwell words.
sm_52 is not sm_50 plus additions: it adds FP16 and sparse-load forms, and
`nvdisasm` renders some sm_50 words differently (a word sm_52 prints as
`ATOM.ADD PT, …` is `ATOMS.CAS.SPIN` under sm_50), so it has its own language;
sm_53 decodes exactly as sm_52.

Each 64-bit language includes only its own generated fields
(`sass_gen_sm<arch>_fields.sinc`, guarded by `GEN_SM<arch>` in the token).

sm_61 and sm_62 decode as sm_60 plus the integer dot products (`IDP.2A`,
`IDP.4A`), which `nvdisasm -b SM60` refuses. They therefore have their own
language, `sass_sm61`: the sm_60 grammar plus `sass_gen_sm61.sinc`, which holds
only those forms. Under it, sm_62 words decode exactly as sm_61 words do.
