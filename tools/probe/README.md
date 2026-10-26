# tools/probe — encodings from black-box probing of nvdisasm

These tools derive SLEIGH constructors by probing `nvdisasm --binary`:
they watch how nvdisasm's rendering changes as bits of a word change.

## Method

For each seed word:

1. **Flip every bit** (`model.probe`). A flip that makes nvdisasm refuse the
   word, change the base mnemonic, or change the kinds of operands marks a
   *fixed* bit. A flip that changes nothing marks an *ignored* bit. Every other
   flip is aligned, atom by atom, against the seed's rendering to see which part
   of the text it moved.
2. **Group** bits that move the same part of the text, then **enumerate** each
   group, or fit a numeric rule when it is wide (signed/scaled offsets,
   PC-relative targets, IEEE immediates).
3. **Split out aliases.** A value that changes the text somewhere else becomes
   its own child form: a source register equal to `RZ` (`IMAD.MOV`), or a
   power-of-two multiplier (`IMAD.SHL`).
4. **Factor** chains of dotted modifiers into independent slots. Groups that
   interact are enumerated jointly.
5. **Verify** each model against random combinations of its fields, plus
   randomised ignored bits, before anything is emitted.

`emit.py` turns verified models into SLEIGH:

- fixed bits become pattern constraints;
- register fields become attached register variables;
- small groups become name lists;
- wide groups become computed values;
- each operand nvdisasm prints is exactly one sub-table, so Ghidra's operand
  list matches nvdisasm's.

Floating-point immediates are displayed as their IEEE bit pattern, because
SLEIGH cannot print floats. The comparison counts such a word as matching only
when that pattern encodes exactly the value nvdisasm prints.

Some forms need more than one seed. A numeric field probed at a special value
(0, 1 or a power of two) moves the mnemonic as well as the number
(`IMAD.MOV`, `IMAD.IADD`, `IMAD.SHL`), so such a form is probed again from a
generic value and the special values, alone and with each source register at
`RZ`, become alias children. A seed word that differs from every form of its
class in bits those forms hold fixed is probed as a form of its own.

## Telling forms apart

SLEIGH chooses between two constructors only when one pattern is contained in
the other. An alias child therefore inherits every bit its parent holds
constant. Where two generated forms still overlap and SLEIGH cannot order them
(`sleigh -l`), words in the overlap are decoded by nvdisasm and the form that
renders them correctly gets an extra copy restricted to the overlap, with its
alias children, so it is the more specific one there.

## Semantics

`transplant.py` finds, for each generated constructor, the hand-written
constructor that decodes the same words exactly (Ghidra reports which
constructor it used: `ghidra_scripts/CtorAt.java`). It copies that
constructor's p-code, rebinding operands by position. Where no hand-written
constructor decodes the form exactly, `semantics.py` supplies a generic body
that keeps data flow:

- branches, calls and returns are real control flow;
- loads and stores go to the right address space;
- every other instruction writes its destination with a per-mnemonic user
  operation over its sources.

## Merging

`build_merged.py` compiles the hand-written sub-tables, the generated
constructors, and the hand-written root constructors that are still needed. A
hand-written root is dropped only when the generated layer renders at least as
many of its observed words exactly. The observed words are the seed words plus
every instruction in `test/cubins`. A second pass also drops hand-written roots
that intercept words the generated layer renders correctly. `install.py`
writes the result into `data/languages/`, wrapping each replaced root in
`@ifndef GEN_SM<arch>` so the shared `.sinc` files still serve every
architecture.

## Running

```sh
export PROBE_WORK=/path/to/workspace        # see config.py for its layout
export PROBE_NVDISASM=/path/to/cuda-12.6/bin/nvdisasm
python3 batch.py 80                         # probe every seed form -> models_sm80.pkl
python3 transfer.py 80 86                   # reuse sm_80 models that verify on sm_86
python3 build_merged.py 80 --by-words --transplant
python3 install.py ../.. 80
```

The seed words are an input (`$PROBE_WORK/seeds/sm_<arch>.jsonl`). They decide
only which parts of the encoding space get probed.
