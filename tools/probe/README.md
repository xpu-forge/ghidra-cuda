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

Two more rules keep the emitted grammar exact:

- **Optional operands.** A trailing immediate that nvdisasm omits at one value
  (zero, or a default such as R2P's `0xffff`) is a group, not a fixed bit. The
  emitter makes two forms: one with that value pinned and no operand, and one
  that always prints it, so Ghidra's operand count matches.
- **Bridge bits.** A bit that moves two separate places of the text (VADD's
  `.PO` also drops the immediate's sign) can chain fields into one group too
  wide to enumerate. Such a bit is pinned, and a child form is probed for its
  other value.
- **Pattern conflicts.** SLEIGH folds only single-constructor sub-tables into
  a root pattern, so an alias child is not always more specific than its
  parent, and SLEIGH does not backtrack when its silent choice fails.
  `sleigh -l` names every pair it cannot order; the form that renders the
  overlapping words right is split into a copy that also carries the other's
  fixed bits and copies disjoint from it, until no pair is left.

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

A body is copied only when every hand-written root a form's sample words reach
(as the same instruction) has the same body. One generated form often covers
words several hand-written roots tell apart (`ISETP` and `ISETP.U32`,
`IADD` and `IADD.X`); such a form is emitted once per value of the group that
best separates them, and the vote is taken again per copy, over several
rounds. The vote uses the hand-written grammar alone (`hw_language`), so
generated layers already installed in the arch's language hide nothing.

Every copied body and every precise template is then checked by running it:
`ghidra_scripts/PcodeAt.java` dumps the p-code of each observed word under the
merged and the hand-written language, and `pcodeeval.py` runs both on random
machine states. A body that writes a different value, stores differently or
branches differently on a word both languages render exactly is copied again
reading the hand-written operand sub-tables themselves (they can export a
modified value, such as `-|R|`, `R.H1` or `!P`); if that also differs, or
does not compile, the form keeps the generic body. Hand-written fields and
sub-tables of another token than the generated one are given aliases or
copies in the generated token. Templates hold only for operands printed
without modifiers and for every modifier the form's mnemonic can print.

A form whose hand-written roots still disagree after splitting, or whose
copied body failed the check, gets one more constructor per hand-written root
its words reach: the form's display, restricted to that root's whole pattern,
with that root's body over the root's own operand sub-tables. It is more
specific than the form, so it takes exactly the words the root decodes; a copy
that does not compile or fails the check is withdrawn. Last, a generated form
none of whose exactly rendered words only it renders exactly, and that still
gives words the hand-written grammar renders exactly a generic body, is left
out and the roots of those words kept, in halves, undoing any set that loses
an exactly rendered observed word.

Forms probed from a word nvdisasm prints as a reserved encoding (`INVALIDn`,
`???n`) are not used. A form that renders some observed words wrong on a bit
it took for ignored is pinned on that bit. A kept hand-written root whose
own canonical word (the one `tests/test_synth_grammars.py` builds) a generated
form renders exactly as nvdisasm does, and that decodes no observed word, is
replaced too.

On sm_5x/6x every fourth word is a control word, recognised by its top four
bits being zero, which instructions such as `FADD32I` and `LOP32I` share. A
control word marks the three words it schedules as instruction slots (the
`pslot` context in `sass_pascal_base.sinc`), and generated forms whose top
four bits are zero match only there; the scoring scripts mark each probed
word's slot the same way.

Observed words whose fixed bits no model shares (a seed group whose first
seed decoded as another instruction) are probed, opcode by opcode, as forms of
their own. A hand-written root stays while it is the only decoder of an
observed word. Maxwell languages use Pascal's hand-written grammar the same
way: a root is kept or replaced by what it renders on Maxwell words.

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
python3 build_merged.py 80 --by-words --transplant
python3 install.py ../.. 80
```

`reprobe.py <arch> [--failing] [--missing] [CLASS ...]` probes some classes
again after a change to the probe and updates the pickle. `build_extra.py 61 60`
emits only the forms whose words the base arch's nvdisasm refuses (IDP on
sm_61) as an extra layer over the base arch's merged language.

The seed words are an input (`$PROBE_WORK/seeds/sm_<arch>.jsonl`). They decide
only which parts of the encoding space get probed.
