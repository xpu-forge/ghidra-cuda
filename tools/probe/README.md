# tools/probe — encodings from black-box probing of nvdisasm

## Which tools built which grammar

Each architecture family's grammar was built by its own copy of these tools,
and those copies differ. The copy that built a family's installed grammar is
kept beside this directory, unchanged except for the path to the repository
root, so any architecture can be rebuilt exactly as installed:

| directory | architectures |
|---|---|
| `tools/probe/pascal/` | sm_50, sm_52/53, sm_60, sm_61/62 |
| `tools/probe/turing/` | sm_70, sm_72, sm_75 |
| `tools/probe/ampere/` | sm_80, sm_86/87, sm_89 |
| `tools/probe/hopper/` | sm_90 |
| `tools/probe/blackwell/` | sm_100, sm_101, sm_103, sm_120/121 |

The tools in this directory combine all five copies: the Turing, Ampere,
Hopper and Blackwell ones, and the Pascal one's support for the 64-bit-word
architectures (see *Maxwell and Pascal* below). They do not reproduce any family's installed grammar byte for byte:
a rebuild with them gives every architecture the other families' changes too,
and has to pass the checks again before it is installed. Once every
architecture has been rebuilt with them, the per-family copies go.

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

Several refinements keep a model from being thrown off by its seed:

- **Generic seeds.** A seed whose number sits at a special value (0, 1, a
  power of two) or whose register is `RZ` hides aliases: one bit flip turns
  `IMAD R8, R96, 0x40, R24` into `IMAD.MOV`, which merges the immediate with
  the mnemonic. When a model does not verify, it is probed again from the same
  word with such fields set to values with several bits set and to a real
  register, and the better model is kept.
- **Special values.** A number that prints differently at 0, 1, a power of
  two or all-ones is fitted without those values; each that differs becomes a
  child form, also in combination with each zero register (`IMAD.SHL` needs
  the addend to be `RZ`) and next to a real register when the seed's was
  `RZ`.
- **Mode bits.** One or two bits that reshape a wide field's text (bit 91
  adding `+URx` inside an address) are pinned, and each other value is probed
  as a child form. A bit that changes the mnemonic's modifiers and changes a
  number by other than one bit's worth (`RET.ABS 0x10` becoming
  `RET.REL 0x140`) is a mode bit too: it is held fixed, so each mode is
  learned as a form of its own.
- **Fullest seed.** Among a class's seed words with equally few special
  values, the one with the most printed parts is probed first: an elided
  offset or register hides its field.
- **Split numbers.** A number may sit in two bit ranges with a mode bit
  beside them (`RET`'s target in bits 16-23 and 34-81, bit 85 choosing
  `.ABS` or `.REL`): the stray bits are pinned and the ranges fitted as one
  number. With the stray bits pinned, runs that are fields of their own
  (`LDGSTS`'s uniform register and offset) are fitted or enumerated apart.
- **Bridge bits.** A bit that moves two separate places of the text chains
  unrelated fields into one group too wide to enumerate (`REDG`'s bit 71
  turns `[Ra.64+URx]` into `desc[URx][Ra.64]`): it is pinned, and each other
  value is probed as a child form.
- **Bits that matter only together.** A bit that changes nothing at the seed
  can matter once bits the seed holds at zero are set (`BAR`'s bit 9 picks an
  immediate count from bits 42-53). When verification fails with no group
  to blame, the ignored bit whose reset renders the most failing words right
  is pinned at the seed's value.
- **Child forms from generic seeds.** A child form that does not verify is
  probed again from a generic seed, checked at the zero register as well (a
  child pinned at `RZ` with a zero offset prints `[RZ]`, hiding that a
  non-zero offset prints alone and unsigned).
- **Alternate roots.** A class's other seed words that the model declines
  (a bit refused at the seed but valid with another field value) are probed as
  further root forms.
- **Unclaimed words.** Observed words that nvdisasm decodes but no model's
  pattern takes (a field the seed's probe held fixed, such as a destination
  at its zero register, has another value in real code) are probed, opcode
  by opcode, as forms of their own.
- **Observed words.** Before emission every model is checked against every
  seed and corpus word it accepts. A word it renders wrongly gets a child form
  pinned at its special number, or the value causing it is declined; a child
  form that renders randomly drawn words wrongly is pruned rather than
  dropping the whole model, and so is a child form with a group emit cannot
  express (it would be emitted as its seed's literal text, matching words it
  does not constrain). Where one form renders an observed word right and
  another wrongly, the wrong one gets a child form pinned at the value of the
  group its rendering depends on (`TXQ`'s `.B`, under which a register field
  of 255 prints `???255`), so the order SLEIGH gives the two does not
  matter.

`emit.py` turns verified models into SLEIGH:

- fixed bits become pattern constraints;
- register fields become attached register variables;
- small groups become name lists (a decimal number split over several bit
  ranges, `UF2FP`'s `???0`, one constructor per value);
- wide groups become computed values;
- each operand nvdisasm prints is exactly one sub-table, so Ghidra's operand
  list matches nvdisasm's.

A child form is narrowed to its parent's effective pattern (the bits SLEIGH
sees the parent constrain), so SLEIGH treats it as the special case. SLEIGH
only accounts for a sub-table by the bits all of its constructors agree on, so
two kinds of conflict are resolved empirically after compiling: pairs that
`sleigh -l` reports as indistinguishable, and observed words that a form takes
although it cannot decode them. In both cases the form that renders the word
right (checked against nvdisasm) gets a copy restricted to the overlap, which
SLEIGH then prefers.

Floating-point immediates are displayed as their IEEE bit pattern, because
SLEIGH cannot print floats. The comparison counts such a word as matching only
when that pattern encodes exactly the value nvdisasm prints.

## Semantics

`transplant.py` finds, for each generated constructor, the hand-written
constructor that decodes the same words exactly (Ghidra reports which
constructor it used: `ghidra_scripts/CtorAt.java`). It copies that
constructor's p-code, rebinding operands by position. A body is copied only
when every hand-written root the form's sample words reach has the same body:
one generated `ISETP` form covers every comparison, which the hand-written
grammar gives separate constructors. Such a form, when it decodes compiled
code, is emitted once per value of the group that decides which hand-written
root applies (with room in the `.sla`, any form; a group that only narrows
the roots is split first and the copies split again), and the vote is taken
again for each copy. Roots that decode the word as another instruction (the
catch-all among them) are not counted. Where no hand-written
constructor decodes the form exactly, or its roots disagree, `semantics.py`
supplies a generic body that keeps data flow:

- branches, calls and returns are real control flow;
- loads and stores go to the right address space;
- every other instruction writes its destination with a per-mnemonic user
  operation over its sources.

Precise templates (`FADD`, `IADD3`, loads and stores, ...) are used only when
every modifier of the form is literal text; a form whose mnemonic carries a
group (`LDS.U8` and `LDS.S8` in one form) gets the generic body.

An operand sub-table exports a value only when its printed text says nothing
the value leaves out. A modifier group in front of the value (`-`, `|..|`,
`!`, `~`) becomes one constructor per value, each exporting what that word
means (a negated or absolute float, a negated integer, an inverted
predicate); the `.reuse` hint is display only. Addresses export the sum of
their parts, a `.X4`-style scale included; anything else exports nothing, and
a body reading such an operand is not copied.

### Checking the p-code

`build_merged.py --transplant` then checks the semantics it chose
(`pcode_check.py`, `ghidra_scripts/PcodeAt.java`). For every observed or
sampled word that both the merged and the hand-written language render
exactly like `nvdisasm`, it runs the two languages' p-code on the same random
machine states and compares what each leaves behind: registers and memory
written, branches taken, user operations called. A form that acts differently
on any word is split by the modifier group that separates the failing words
from the others when there is one; otherwise it is offered the next
hand-written body (each root's, with operands rebound to the generated
sub-tables, then each root's reading the operands through its own sub-tables,
such as a 64-bit register pair), and after that it keeps generic semantics. A
body whose extra sub-tables make the form stop decoding a word it decoded
before is withdrawn. The build ends with no observed word whose generated
p-code differs from the hand-written grammar's; words the hand-written grammar
does not render exactly have no reference and are not checked.

### Not worse than the hand-written grammar

A form left with generic semantics may still take words a hand-written root
renders exactly. For each such root the form gets a copy restricted to the
root's own pattern, with the root's body reading the root's own operand
sub-tables as hidden operands: the text is the generated form's, the p-code
the hand-written one, and SLEIGH prefers the copy on the words both match
because its pattern is narrower. Where the root renders only some of the
form's words right, the copies are limited to the values of a group of the
form for which it does; where no one group separates them, one narrow copy
per combination of enumerated values that compiled code uses and the root
renders right. A copy that costs any observed word its exact
rendering, does not compile, or acts differently in the p-code check is
removed. When all the copies would not fit the `.sla` (on sm_90 they inflate it
to 23 MiB), those for compiled code's words go first and the copies on the
heavy hand-written `IMAD` roots last; the longest run that fits is kept, the
copy that does not is skipped and the rest tried again, and copies SLEIGH
refuses (identical patterns) are dropped by name. Integers a special-value form
prints literally (`IMAD.MOV`'s `0x1`) are exported as constants.
removed. A copy is more specific than its form but not than the form's
alias children, so each child carries a copy of it with the child's own body,
which keeps the child the more specific; a copy that still takes words from
another form, or whose words then decode as nothing, is left out. Integers a
special-value form prints literally (`IMAD.MOV`'s `0x1`) are exported as
constants. An operand the body writes is its register even at `RZ` (a source
at `RZ` reads as the constant 0).

A form probed from a seed whose number sits at a special value (0, 1, a power
of two) is tried at generic values of that number; where `nvdisasm` renders
them differently (`IMAD.SHL` at `0x2`, plain `IMAD` at `0x3`), the form holds
only at the seed's value.

## Merging

`build_merged.py` compiles the hand-written sub-tables, the generated
constructors, and the hand-written root constructors that are still needed. A
hand-written root is dropped only when the generated layer renders at least as
many of its observed words exactly. The observed words are the seed words plus
every instruction in `test/cubins`. Words near the seed words that `nvdisasm` accepts can be added as further observed words (`$PROBE_WORK/seeds/extra_sm<arch>.jsonl`); they shape the forms like the seed words do but are not scored. A root is kept, though, while it is the
only decoder of an observed word that names `nvdisasm`'s mnemonic, so no
instruction the hand-written grammar decoded is lost. A second pass also drops
hand-written roots
that intercept words the generated layer renders correctly, and a third puts
back a replaced root when that raises the number of observed words decoded
exactly. A replaced root comes back at the end when no form decodes one of
its observed words any more, unless that costs words elsewhere and no word of
compiled code needs it. Ghidra cannot load a `.sla` that inflates past 16 MiB, so when the
kept roots make the merged language larger than 15.5 MiB the hand-written
`IMAD` roots, which cost most of it, are given up before anything decodes
with it. `install.py`
writes the result into `data/languages/`, wrapping each replaced root in
`@ifndef GEN_SM<arch>` so the shared `.sinc` files still serve every
architecture. Re-installing an architecture first removes the guards its
earlier install left. Generated files larger than the repository's 500 KB
file limit are written as consecutive parts that `sass_gen_sm<arch>.sinc`
includes.

Close relatives share models: `transfer.py 80 86` re-targets every verified
sm_80 model at sm_86 (its seed must render the same, bits it ignored are
flipped again, and the whole tree is verified against the destination's
nvdisasm) and probes afresh only the classes that do not carry over.

A bit whose flip only adds or drops an operand (nvdisasm leaves out a `PT`
predicate output, for instance) is a field with an optional operand, not
part of the form's identity.

## Maxwell and Pascal

sm_50, sm_52/53, sm_60 and sm_61/62 have 64-bit instruction words, packed
three to a 32-byte bundle behind a scheduling-control word. Every fourth word
is a control word, recognised by its top four bits being zero, which
instructions such as `FADD32I` and `LOP32I` share. A control word marks the
three words it schedules as instruction slots (the `islot` context in
`sass_pascal_base.sinc`), and generated forms whose top four bits are zero
match only there; the Ghidra scripts mark each probed word's slot the same
way. The hand-written grammar is Pascal's (`sass_pascal_*.sinc`) for all four;
a Maxwell language keeps or replaces its roots by what they render on
Maxwell words, like any other. Each language's generated fields go in their
own file (`sass_gen_sm<arch>_fields.sinc`), included in the 64-bit token only
when that language is built. A kept hand-written root that SLEIGH cannot
order against a generated form (`sleigh -l` on the merged language), and
that renders some of the overlap wrongly where the form renders all of it
right, gives the overlap to the form: the form gets a copy restricted to the
root's pattern (`build_arch.order_hw_overlaps`).

Pascal's hand-written grammar spreads its fields over several tokens; a
generated constructor has one, so a hand-written body or root pattern that
reads a field of another token reads an alias of it in the generated token,
and a sub-table of another token is copied over it (`transplant.MAIN`).
Pascal operands print modifiers (`R8.CC`, `R16.H1`, `-R24`) whose generated
sub-tables export no value; a body offered over the root's own operands
reads every operand through the root's fields and sub-tables. Where a root
renders only some of a form's words right, its copies are restricted to the
modifier values it renders right, whatever the registers.

The probe records numbers with spellings of their own (R2P's mask, elided
at `0xffff`; `[RZ]` for a zero address), printed prefixes and optional
numeric operands; the emitter makes forms of these as it does of optional
register operands, and a `{...}` list is one operand.

The p-code templates (`semantics.SELECTED`, the `tpl_*.py` modules) and the
splits made for them were fitted on sm_80 SASS, another instruction set:
they are not used below sm_70 (`semantics.templates_apply`). The plain
structural bodies (control flow, loads and stores, moves, `FADD`/`FMUL`/
`FFMA`) are, and are checked against the hand-written grammar's p-code like
every other body.

`build_extra.py 61 60` emits only the forms whose words the base arch's
nvdisasm refuses (IDP on sm_61) as an extra layer over the base arch's merged
language. `reprobe.py <arch> [--failing] [--missing] [CLASS ...]` probes some
classes again and updates the pickle.

## Running

```sh
export PROBE_WORK=/path/to/workspace        # see config.py for its layout
export PROBE_NVDISASM=/path/to/cuda-12.6/bin/nvdisasm
python3 batch.py 80                         # probe every seed form -> models_sm80.pkl
python3 transfer.py 80 86                   # reuse sm_80 models that verify on sm_86
python3 batch.py 80 --only=classes.txt      # re-probe listed classes, keep the better
python3 build_merged.py 80 --by-words --transplant
python3 install.py ../.. 80
GHIDRA_TEST=/path/to/test-ghidra python3 synth_guard.py ../.. 80
```

`synth_guard.py` runs the grammar self-test (`tests/test_synth_grammars.py`)
and compiles out, through `$PROBE_WORK/guard_sm<arch>.txt` and `install.py`,
the hand-written root constructors the generated layer shadows.

The seed words are an input (`$PROBE_WORK/seeds/sm_<arch>.jsonl`). They decide
only which parts of the encoding space get probed.
