# Phase 3 Gap Audit — ghidra-cuda SASS Coverage

Read-only review of where the repository stands relative to production-grade
NVIDIA SASS coverage, as a snapshot.

## 1. Current state (factual)

### SLEIGH constructor count

Counting top-level constructors (lines beginning with `:`) per `.sinc` file:

| File | Constructors | Lines | Unique `op_full` |
| ---- | -----------: | ----: | ---------------: |
| `sass_base.sinc` (registers, tokens, sub-tables) |   0 |  487 |  0 |
| `sass_int.sinc` (shared, sm_70+) | 107 | 1286 | 78 |
| `sass_float.sinc` (shared, sm_70+) | 107 |  964 | 64 |
| `sass_memory.sinc` (shared, sm_70+) |  33 |  420 | 21 |
| `sass_control.sinc` (shared, sm_70+) |  11 |  153 | 11 |
| `sass_misc.sinc` (shared, sm_70+) |  32 |  330 | 28 |
| `sass_volta.sinc` (sm_70 specific) |   2 |   56 |  2 |
| `sass_turing.sinc` (sm_75 specific) |   6 |   75 |  6 |
| `sass_hopper.sinc` (sm_90 specific) |  24 |  320 | 24 |
| `sass_blackwell.sinc` (sm_100 specific) |  17 |  204 | 17 |
| `sass_pascal_base.sinc` |   1 |  277 |  0 |
| `sass_pascal_int.sinc` |  77 |  576 | 77 |
| `sass_pascal_float.sinc` |  13 |  125 | 13 |
| `sass_pascal_memory.sinc` |  32 |  271 | 20 |
| `sass_pascal_control.sinc` |  21 |  215 | 20 |
| **Total** | **483** | **5759** | **380 unique opcodes** |

Volta+ stack (sm_70/75/80/86/89/90/100) shares the 290-constructor "core" set
plus its arch-specific layer. Pascal (sm_60/61/62) is a separate 144-constructor
stack with its own 64-bit token layout.

### Variants / SMs covered

From `data/languages/sass.ldefs` — 11 language IDs, 5 distinct `.sla` builds:

| Family    | Compute caps                  | Grammar build         |
| --------- | ----------------------------- | --------------------- |
| Pascal    | sm_60, sm_61, sm_62           | `sass_sm60.sla`       |
| Volta     | sm_70                         | `sass_sm70.sla`       |
| Volta     | sm_72                         | `sass_sm72.sla`       |
| Turing    | sm_75                         | `sass_sm75.sla`       |
| Ampere    | sm_80, sm_86, sm_89           | `sass_sm80.sla`       |
| Hopper    | sm_90 (incl. sm_90a)          | `sass_sm90.sla`       |
| Blackwell | sm_100 (incl. sm_120 via ID)  | `sass_sm100.sla`      |

sm_87 (Orin / Jetson AGX Orin), sm_120 standalone ID, and Maxwell (sm_50/52/53)
are **not** in the ldefs. README notes Maxwell is intentionally rejected.

### Opcode CSV

- File is **`data/sass_opcodes_sm80.csv`**, not `docs/opcodes.csv` as the audit
  brief assumed.
- **49 rows** (sm_80 only).
- Columns: `opcode_hex, mnemonic, category, description, operand_pattern`.
- No `UNVALIDATED` flag column. No `needs_verification` flag column. No
  cycle/latency/register-class columns.
- File is reference documentation only — nothing in the build, tests, or CI
  reads it. Source of truth is the `.sinc` grammar (380 unique `op_full`
  values across families).

### Test corpus

- `test/cubins/` — **68 files** (66 cubins + 2 fatbins + a `THIRD_PARTY_LICENSES.md`).
  Architecture split: 1 each of sm_60/61/70/72/75, 9 each of sm_80/86/89/90,
  5 of sm_100.
- `test/cuda/` — 9 hand-written CUDA sources, each with sm_80 `.cubin`,
  `.nvdisasm`, and `.sass` golden. No corresponding goldens for sm_86/89/90/100;
  ground-truth diff currently only possible at sm_80.
- `tests/decode_baseline.json` — 46 cubins enrolled in the regression budget.
  Aggregate **4,972 instructions** across the baselined set; **only one cubin
  has non-zero allowance** (`cudatest_sm_75.cubin` allows 3 UNKNOWN; comment
  notes 7 isolated rare opcodes). Everything else: `unknown_max = 0`.
- `tests/decompile_snapshots/` — 41 golden `.c` files for byte-equivalent
  decompiler-output regression checks.
- `tests/synth/` — synth-grammar self-test generator + verifier scripts
  (`generate_synth_cubin.py`, `VerifySynthCubin.java`, `DumpUnknownArch.java`,
  `SnapshotDecompile.java`).

### README-claimed coverage

- Hand-kernel suite at **100%** across sm_80/86/89/90/100 (861 instructions
  for sm_80 alone; sm_86/89 add ~860 more; sm_90/100 add comparable counts).
- Per-SM real-cubin decode rates: sm_60/61/70/72/80/86/89/90/100 = 100%;
  sm_75 = 99.1% (3 anomalous bit patterns accepted as locked-in baseline).

### Validation pipeline

`.github/workflows/ci.yml` (352 lines) runs the following jobs on every push/PR:

1. `check-format` — pre-commit hooks (lint/format).
2. `security` — Trivy, Bandit, TruffleHog secret scan.
3. `build` — downloads latest Ghidra, compiles SLEIGH (`sleigh -a`), runs
   `gradle buildExtension`, generates SBOM, attests provenance.
4. `test-synth` — synth-grammar self-test, **matrix-fanned over sm_60, sm_70,
   sm_75, sm_80, sm_90, sm_100** (sm_72/86/89/100/120 not in matrix; they
   inherit base grammar so they coast).
5. `test-decode` — runs `tests/test_real_cubin_decode.py` against every cubin
   in `decode_baseline.json`; asserts `unknown_count <= unknown_max`.
6. `test-decompile-snapshots` — byte-equivalent regression on 41 golden
   decompiler outputs.

Local-only (not CI): `scripts/ci_test.sh` — Docker-compiles fresh cubins
via `nvidia/cuda:12.6.3-devel-ubuntu22.04` and runs `DumpUnknown.java` headless
against sm_80 fixtures. The fresh-compile step is **not** wired into GH
Actions — CI consumes committed cubins only.

### Java analyzers / loaders present

- `src/main/java/sass/CubinLoader.java` — custom CUDA-ELF loader.
- `src/main/java/sass/FatbinLoader.java` — fatbin container parser.
- `src/main/java/sass/CubinAnalyzer.java` — post-load kernel-metadata analysis.
- `src/main/java/ghidra/app/util/bin/format/elf/extend/CUDA_ElfExtension.java`
- `src/main/java/ghidra/app/util/bin/format/elf/relocation/CUDA_ElfRelocationHandler.java`
- Five post-script analyzers under `scripts/`: `AnalyzeGPU`,
  `AnnotateDivergence`, `AnnotateShuffles`, `AnalyzeMemoryPatterns`,
  `InferParamTypes`, `AnnotateTensorOps`.

## 2. Gaps relative to "production"

### Grammar coverage

- **46 constructors are explicitly marked `needs verification`** across the
  arch-specific layers: 16 in `sass_blackwell.sinc`, 25 in `sass_hopper.sinc`,
  3 in `sass_volta.sinc`, 2 in `sass_turing.sinc`. Bit-level encodings are
  best-effort from public RE sources; no per-opcode diff against `nvdisasm`
  output has been recorded.

  Was 47. The first one checked did not survive: `F2FP.E2M1` at `0x344` in
  `sass_blackwell.sinc` was withdrawn, not verified. `nvdisasm --binary`
  decodes `0x344` as `CALL.REL.NOINC` on SM75, SM80, SM90, SM100 and SM120
  alike and rejects every F2FP-shaped word there, and the real `F2FP` is
  `0x23E`. That is one data point, not a rate, but it is the reason the
  remaining 46 should be treated as claims rather than as coverage.
- **No HMMA / IMMA / BMMA test kernels**. `sass_volta.sinc` defines
  `HMMA.884`, `sass_turing.sinc` defines `HMMA.16816.F16.F16` and `.F32.F16`,
  but `test/cuda/*.cu` contains no kernel that emits any HMMA/IMMA. Same for
  WGMMA on sm_90 and TCGEN05/UMMA on sm_100 — the only sm_90 fixtures are
  the scalar kernels (saxpy, matmul, atomic_histogram, etc.), which compile
  to plain FFMA, not wgmma. **Hopper/Blackwell tensor paths are grammar-only,
  decode-only-on-synthetic.**
- **Synth grammar self-test is `xfail` for sm_70 / sm_75 / sm_80 / sm_90 /
  sm_100.** Comment in `tests/test_synth_grammars.py` line 91-103: post the
  `instr_lo+instr_hi → instr128(128)` token-merge refactor, Sleigh throws
  `Scalar.<init> Bit length must be >= 1 and <= 64`. Only Pascal (sm_60)
  passes synth — meaning the every-constructor reachability guarantee
  currently only holds for the Pascal grammar. Volta+ relies on real-cubin
  regression as its sole correctness gate.
- **Pascal `:S2R rd` is a generic catch-all on op_full=0xF0C8** that overlaps
  with eight specific `S2R rd, "SR_xxx"` constructors at the same opcode in
  `sass_pascal_memory.sinc`. Intentional (the comment says so), but it means
  any sub-register-index not in the explicit list silently decodes as the
  generic `S2R` rather than UNKNOWN — masking unrecognized special-register
  indices in the baseline.
- **sm_87 and sm_120 not enrolled as language IDs.** sm_87 (Jetson Orin) and
  sm_120 are mentioned in README but neither has a `<language>` entry in
  `sass.ldefs`. The ldefs comment claims sm_120 is in scope; the actual
  ID is absent.
- **Pascal sub-op decoders are generic**, per README's own Known Limitations
  section: ISETP/FSETP/DSETP/LOP/MUFU expose generic constructors rather than
  per-comparison/per-mode variants. README is candid that the bit-level
  mapping is undocumented.

### Test corpus

- **No sm_86/89/90/100 versions of `test/cuda/*.cu` goldens.** Only sm_80 has
  `.sass` + `.nvdisasm` ground-truth files. The other SMs have `.cubin` only
  → regression checks them for UNKNOWN-count but not for mnemonic-level
  accuracy against `nvdisasm`.
- **No tensor-core (`HMMA`/`IMMA`/`WGMMA`/`TCGEN05`/`UMMA`) cubin** in
  `test/cubins/`.
- **No TMA fixture.** `CP.ASYNC.BULK*`, `MBARRIER.*`, `WGMMA.*` and the
  related cluster-launch primitives have no cubin coverage.
- **No FP8/FP6/FP4 conversion fixture** for `F2FP.E4M3` / `F2FP.E5M2` /
  `F2FP.E2M3` / `F2FP.E3M2` / `F2FP.E2M1` / `FP82F`.
- **Test/Docker compile path is not in CI.** `scripts/ci_test.sh` mentions a
  Docker-based fresh-compile path but the GH Actions matrix never invokes it
  — meaning committed cubins are the only ground truth, and a stale
  toolchain mismatch could go unnoticed.

### opcodes.csv / catalogue

- The CSV (`data/sass_opcodes_sm80.csv`) is **49 rows, sm_80 only**, missing
  the Pascal, Volta-specific, Turing-specific, Hopper, and Blackwell opcode
  spaces. No verification-status, cycle-count, latency, or register-class
  columns. Not consumed by any tool or test — purely a static reference.
- No machine-readable catalogue that the synth tests, real-decode tests, or
  CI cross-check the grammar against. The grammar is its own source of
  truth.

### Documentation

- **No `PLAN.md`, `ROADMAP.md`, or milestone document** at the repo root or in
  `docs/`. `docs/` contains only `RISK_ASSESSMENT.md`, `STIG_CHECKLIST.md`,
  `SUPPLY_CHAIN.md`. No public statement of M1/M2/M3 scope, no acceptance
  criteria, no per-SM verification owner.
- README claims "~160 unique opcodes" but grammar actually has **380 unique
  `op_full` values** across families — the stated figure is stale and likely
  refers to sm_80 only.

### Known missing Hopper/Blackwell coverage (specific instructions)

Spot-checked against PTX 8.x and SASS RE notes — not present as constructors:

- **`UTLB.*`** (uniform TLB / TMA descriptor scratch) — not in grammar.
- **`BAR.SYNC` variants** beyond the single Ampere form: no `BAR.SYNCALL`,
  no `BAR.ARV`, no `BAR.RED` variants.
- **`DEPBAR.LE` variants** — single `DEPBAR` constructor only.
- **`LDGSTS` modifiers** (`.E.128`, `.ZFILL`, `.LTC256B`) — base `LDGSTS`
  is modeled via a pcodeop hook in `sass_base.sinc` but no dedicated
  constructor with modifier-bit decoding.
- **`REDUX.SYNC` per-op variants** — covered as a single pcodeop, not
  per-aggregation (.ADD/.MIN/.MAX/.AND/.OR/.XOR).
- **TMA gen2 / cluster-launch modifier bits** on the same opcode words as
  Hopper's gen1 — Blackwell layers semantics on existing opcodes but those
  modifier bits are not pattern-matched.
- **`tcgen05.mma` shape/type sub-variants** — single `op_full=0xD22`
  catch-all with no shape/precision decoding.

### Update: the corpus is not the encoding space (2026-09-02)

The counts above -- and the `needs verification` markers they track -- were
derived from what the cubin corpus exercises. That understates the gap: a
compiler-output corpus reaches only a fraction of the constructors the grammar
defines.

`docs/ACCURACY.md` now describes a second measurement that drives the grammar
against synthesised words with `nvdisasm --binary` as the oracle, one per
constructor the grammar defines and more. It found and fixed
nine encoding defects that change zero decodes on the corpus, and it lists the
disagreements left open. **`needs verification` counts are unchanged by that
pass** -- none of the arch-specific constructors it covers were retired or
confirmed -- but the sweep is now the cheapest way to retire them, and M2 below
should be read as "capture goldens the sweep cannot reach" rather than as the
only route.

## 3. Recommended next milestones

**M2 — Tensor-core ground truth.** Add `tensor_hmma.cu` (sm_70/75/80),
`tensor_wgmma.cu` (sm_90), `tensor_tcgen05.cu` (sm_100) to `test/cuda/`,
compile via Docker, capture `.nvdisasm` goldens. Wire each into
`decode_baseline.json`. Acceptance: every `needs verification` constructor in
volta/turing/hopper/blackwell either gets retired or gets a real cubin
exercising it.

**M3 — Restore synth round-trip for Volta+.** Bisect the
`Scalar.<init> bit length` failure introduced by the instr128-token-merge.
Either fix the offending operand handle path or split the token back. Until
this passes, the "every constructor reachable" guarantee is sm_60-only.
Acceptance: `_SYNTH_VOLTA_PLUS_BROKEN` empties out in
`tests/test_synth_grammars.py`.

**M4 — Catalogue parity.** Expand `data/sass_opcodes_sm80.csv` into a
per-SM `data/opcodes/<sm>.csv` covering all 380 `op_full` values, with
columns `(opcode_hex, mnemonic, sm_introduced, verification_status,
sinc_file, sinc_line, cycle_count?, register_class?)`. Add a CI lint that
diffs grammar opcodes against catalogue rows — divergence fails the build.

**M5 — Docker-compile in CI.** Move `scripts/ci_test.sh`'s Docker
fresh-compile pass into a scheduled (weekly) GH Actions job so toolchain
drift surfaces within a release cycle, not at the next manual run.

**M6 — Roadmap doc.** Land a `docs/PLAN.md` with M1-M6 acceptance criteria,
per-SM owner, and `needs verification` retirement order.

## 4. Risk flags

- **Volta+ synth xfail is the single biggest correctness gap.** Real-cubin
  regression catches "did the grammar still decode the same instructions",
  but not "did we silently grow a new constructor that overlaps an existing
  pattern". On Pascal that gap is closed; on every other SM, an ambiguous
  constructor would only be caught if a real cubin happens to exercise the
  collision.
- **`sass_pascal_int.sinc` `:S2R rd is op_full=0xF0C8` overlaps the
  eight `:S2R rd, "SR_xxx" is op_full=0xF0C8 & ra=...` constructors in
  `sass_pascal_memory.sinc`.** SLEIGH should prefer the more specific match
  via the extra `ra=` constraint, but worth a spot-check — the generic
  catch-all could be masking unrecognized special-register indices.
- **`needs verification` density on Blackwell (17/17 arch-specific
  constructors) and Hopper (25/26 arch-specific constructors).** Every
  arch-specific bit pattern on those grammars is best-effort. The 100%
  decode rate on sm_90/100 baselines reflects the fact that the in-tree
  cubins don't exercise WGMMA/TMA/TCGEN05 at all — not that those encodings
  are verified.
- **Cross-SM opcode collisions clean** — apart from the intentional Pascal
  `0xF0C8` case, no `op_full` value is defined in more than one `.sinc`
  file. Hopper and Blackwell carve out previously-unused ranges
  (0x9D0-0x9D6, 0xCC0-0xCFF, 0xD20-0xD2A, 0x340-0x345) cleanly.
- **README states "~160 unique opcodes" — the grammar actually has 380.**
  Mismatch between stated and actual coverage figures. Not a correctness
  issue, but a maintenance / trust-signal issue.
