<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# ghidra-cuda

A Ghidra processor module for disassembling and decompiling NVIDIA SASS (GPU machine code) from CUDA binary (cubin) and fatbin files.

**Supported architectures** (compute capabilities sm_50 through sm_121):

| Family    | Compute capabilities | Grammar                |
| --------- | -------------------- | ---------------------- |
| Maxwell   | sm_50                | `sass_sm50` (64-bit instruction encoding; probe-derived constructors) |
| Maxwell   | sm_52, sm_53         | `sass_sm52` (64-bit instruction encoding; probe-derived constructors) |
| Pascal    | sm_60                | `sass_sm60` (64-bit instruction encoding) |
| Pascal    | sm_61, sm_62         | `sass_sm61` (sm_60 plus the integer dot products `IDP`) |
| Volta     | sm_70                | `sass_sm70` (128-bit, Volta-format) |
| Volta     | sm_72                | `sass_sm72` (sm_70 plus the Xavier additions) |
| Turing    | sm_75                | `sass_sm75` (Volta + IMMA) |
| Ampere    | sm_80                | `sass_sm80` (most mature; baseline of the shared Volta+ core) |
| Ampere    | sm_86, sm_87, sm_88  | `sass_sm86` (one encoding for all three) |
| Ada       | sm_89                | `sass_sm89` |
| Hopper    | sm_90, sm_90a        | `sass_sm90` (Ampere + TMA / wgmma / mbarrier) |
| Blackwell | sm_100               | `sass_sm100` (Hopper + tcgen05 / UMMA / FP8/FP6/FP4) |
| Blackwell | sm_101, sm_110       | `sass_sm101` (Thor; CUDA 13 renamed sm_101 to sm_110) |
| Blackwell | sm_103               | `sass_sm103` (B300 / GB300) |
| Blackwell | sm_120, sm_121       | `sass_sm120` (RTX 50 series, GB10) |

sm_107 cubins are refused: CUDA 13's sm_107 is its own instruction set and no
grammar here reads it the way `nvdisasm` does.

The grammar is measured against `nvdisasm` (CUDA 12.9) on the repository's own test kernels: 18,640 instructions (9,778 distinct instruction words) from 179 Volta-and-later cubins of the kernels in `test/cuda/`, compiled for the 11 architectures from sm_70 to sm_121. **All 18,640 decode and none renders wrongly: 96.6% render character for character as nvdisasm renders them, and the other 3.4% differ only in the spelling of a floating-point immediate, which nvdisasm prints in decimal and SLEIGH can only print as its bit pattern.** That figure excludes nvdisasm's leading `@Px` execution guard, which Ghidra cannot render: an operand placed before the mnemonic prints as its symbol name rather than its value. 11.3% of instructions carry one, so the strict figure counting it as a defect is 88.7%, which is also the ceiling for any Ghidra grammar on this corpus. Words are compared one at a time, so ELF relocation operands (13 in this corpus) are not exercised: the instruction word holds zero, nvdisasm reading the whole ELF prints the symbol, and no SLEIGH grammar can. Pascal (sm_60/61/62) is served by separate files and is not in these numbers; its last measurement was 90% and needs redoing. Only part of that corpus is committed, so the figure cannot be reproduced from the repository alone. See [docs/ACCURACY.md](docs/ACCURACY.md) for the per-architecture breakdown, both conventions, and the method.

That measurement is over compiler output, and compiler output visits only a fraction of what the grammar declares. So the grammar is also driven against words no compiler produced -- one per defined constructor and per opcode value, plus bit-flipped words and uniform random words -- with `nvdisasm --binary` as the oracle, since it decodes raw instruction words with no ELF container. `docs/ACCURACY.md` describes that method, the nine encoding defects it found and fixed (none of which changes a single corpus decode), and the disagreements deliberately left open.

Other architectures inherit the shared sm_80 opcode coverage and add architecture-specific instructions in dedicated `.sinc` files (`sass_volta`, `sass_turing`, `sass_hopper`, `sass_blackwell`, and the `sass_pascal_*` family for the 64-bit Maxwell and Pascal encoding). Each 128-bit language has its own copy of these files (`sass_sm<arch>_*.sinc`) plus a probe-derived generated layer (`sass_gen_sm<arch>*.sinc`). Bit-level encodings for arch-specific instructions are best-effort and marked **needs verification** in the grammar files; verification proceeds by diffing against `nvdisasm` output on cubins compiled for each target. See `test/cuda/compile_all.sh` for the multi-arch compile workflow. Maxwell (sm_50/52/53) is decoded by grammars made entirely of probe-derived constructors (`sass_sm50`, `sass_sm52`; see `docs/ACCURACY.md`); cubins for Kepler and earlier are rejected rather than silently misdisassembled.

## Status

- **Grammar size**: 15 SLEIGH languages (one `.slaspec` each, 21 processor variants in `sass.ldefs`) built from 255 `.sinc` files, most of them per-architecture copies and probe-derived generated layers. When the encoding-space sweep was run, `sass_sm80` compiled 1,230 constructors.
- **Needs-verification density**: 46 constructors are explicitly tagged `needs verification` in the shared family files — 25 in `sass_hopper.sinc`, 16 in `sass_blackwell.sinc`, 3 in `sass_volta.sinc`, 2 in `sass_turing.sinc` — and the per-architecture copies (`sass_sm90_hopper.sinc` and so on) carry the same tags. Read that as claims outstanding rather than coverage: the first one anyone checked, `F2FP.E2M1` at `0x344`, turned out not to exist and was withdrawn (`0x344` is `CALL.REL` on every architecture; the real `F2FP` is `0x23E`). The 100% real-cubin decode rates on sm_90/sm_100 reflect scalar kernels (FFMA, IMAD, control flow); WGMMA / TMA / TCGEN05 / UMMA / FP8-FP6-FP4 paths are grammar-only and not yet exercised by any in-tree cubin.
- **Validation gaps**: only sm_80 has mnemonic-level `.nvdisasm` goldens under `test/cuda/`; the other committed cubins are checked for UNKNOWN count and an instruction floor only. The synth-grammar self-test (`tests/test_synth_grammars.py`) covers sm_60, sm_70, sm_72, sm_75, sm_80, sm_90, sm_100, sm_101, sm_103 and sm_120 (not the Maxwell, sm_61, sm_86 or sm_89 grammars); its earlier Volta+ `xfail` has been removed.

`docs/GAP_AUDIT.md` is an earlier audit snapshot, taken before the per-architecture copies and the probe-derived layers; its constructor counts and milestone list are historical.

## Features

- **Automatic cubin loading** — drag and drop `.cubin` files into Ghidra; no preprocessing needed
- **Fatbin support** — extract cubins from `.fatbin` files via `FatbinLoader.java` or `extract_fatbin.py`
- **All 18,640 instructions of the repository's own test kernels decode, none rendered wrongly** — 179 Volta-and-later cubins (sm_70–sm_121); 96.6% character for character as `nvdisasm`, the other 3.4% differing only in a floating-point immediate printed as its bit pattern; 88.7% under the stricter convention that charges the unrenderable `@Px` guard. Method and per-architecture breakdown in `docs/ACCURACY.md`
- **Instruction classes** — integer, FP32, FP64, memory, control flow, atomics, warp primitives, tensor ops, conversions (coverage figures in `docs/ACCURACY.md`)
- **Predication semantics** — `@Px`/`@!Px` conditional execution modeled in P-code
- **Decompiler output** — produces readable C-like pseudocode with CUDA register names (`threadIdx_x`, `blockIdx_x`), parameter labels, 64-bit register pairs, constant memory references, barrier calls, and loop structures
- **Constant buffer decoding** — `c[0x0][offset]` operands displayed and traced through constmem space
- **GPU address spaces** — global, shared, and constant memory modeled separately
- **Custom cubin loader** — handles CUDA ELF files with overlapping LOAD segments at VirtAddr 0
- **GPU analysis scripts** — five post-analysis scripts for divergence, warp shuffles, memory patterns, parameter type inference, and tensor operations

## Installation

### Build from source

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra
gradle buildExtension
```

This produces `dist/ghidra_<version>_PUBLIC_<date>_ghidra-cuda.zip`.

### Install in Ghidra

1. Open Ghidra
2. **File → Install Extensions**
3. Click the **+** button and select the built ZIP file
4. Restart Ghidra

## Usage

### GUI

1. **File → Import File** and select a `.cubin` file
2. Ghidra auto-detects it as a CUDA binary and uses the SASS processor
3. Click **Analyze** to disassemble
4. Open the **Decompiler** window to see C-like output

### Headless

```bash
analyzeHeadless /path/to/project ProjectName \
    -import kernel.cubin \
    -processor "SASS:LE:64:sm_80" -cspec nvcc
```

### Loading fatbin files

Fatbin files contain embedded cubins for multiple GPU architectures. Extract the cubin first:

```bash
python3 scripts/extract_fatbin.py input.fatbin --list          # List contents
python3 scripts/extract_fatbin.py input.fatbin --sm 80 -o out.cubin  # Extract sm_80
python3 scripts/extract_fatbin.py input.fatbin                 # Extract best SM
```

Then import the extracted `.cubin` into Ghidra.

### Compiling test cubins

With Docker (no local CUDA toolkit needed):

```bash
docker run --rm --platform linux/amd64 \
    -v $(pwd)/test/cuda:/workspace \
    nvidia/cuda:13.5.0-devel-ubuntu22.04 \
    bash /workspace/compile_all.sh
```

## Decompiler Output

The decompiler produces readable pseudocode for CUDA kernels. Example output for `saxpy` (`y[i] = a * x[i] + y[i]`):

```c
void saxpy(int *param_1) {
  int iVar2;
  int threadIdx_x;
  int blockIdx_x;

  iVar2 = blockIdx_x * _UNK_constmem_00000000 + threadIdx_x;
  if (DAT_constmem_00000160 <= iVar2) {
    return;
  }
  // ... FMA: a * x[i] + y[i]
  *(float *)(...) = *(float *)(...) * DAT_constmem_00000164 + *(float *)(...);
  return;
}
```

- `blockIdx_x` / `threadIdx_x` — blockIdx.x / threadIdx.x (CUDA register names in decompiler)
- `DAT_constmem_*` — kernel parameters from constant bank 0
- `BarrierSync()` — \_\_syncthreads()
- GPU-specific ops shown as named pcodeops (Hfma2, ShflSync, VoteAny, etc.)
- 64-bit pointer pairs from 32-bit register halves are widened and visible in output

## GPU Analysis Scripts

Five Ghidra analysis scripts are provided under `scripts/`. The extension zip installs them, with `AnalyzeGPU.java`, as the extension's `ghidra_scripts/`, so they appear in Ghidra's Script Manager. Run them individually or all at once with `AnalyzeGPU.java`.

### AnnotateDivergence.java

Marks BSSY/BSYNC regions to show warp divergence boundaries. Annotates predicated branches with `@Px` / `@!Px` labels. Places pre-comments on each BSSY instruction indicating the convergence point.

### AnnotateShuffles.java

Annotates SHFL/SHFL.SYNC instructions with the shuffle mode (UP, DOWN, BFLY, IDX) and detects common warp reduction patterns (e.g., butterfly reduction chains).

### AnalyzeMemoryPatterns.java

Classifies every load and store by address space (global, shared, local). Flags likely coalesced accesses (stride-1 patterns off `threadIdx_x`) and marks uncoalesced or gather/scatter patterns.

### InferParamTypes.java

Heuristic type inference for kernel parameters passed through constant bank 0. Labels parameters as pointer, int, or float based on usage context (address arithmetic, FP instructions, etc.).

### AnnotateTensorOps.java

Annotates HMMA, IMMA, and HFMA2 tensor core instructions with their matrix shape, data type, and accumulator mode. Groups related HMMA sequences into logical warp-level matrix multiply blocks.

### AnalyzeGPU.java

Runs all five scripts above in sequence. Use this as the entry point for a full GPU analysis pass.

```bash
analyzeHeadless /path/to/project ProjectName \
    -import kernel.cubin \
    -processor "SASS:LE:64:sm_80" -cspec nvcc \
    -scriptPath scripts \
    -postScript AnalyzeGPU.java
```

## Architecture

```
data/languages/
├── sass.ldefs                # 21 processor variants mapped onto 15 grammars
├── sass_sm<arch>.slaspec     # One spec per grammar: sm50, sm52, sm60, sm61, sm70, sm72,
│                             #   sm75, sm80, sm86, sm89, sm90, sm100, sm101, sm103, sm120
├── sass_sm<arch>_base.sinc   # Registers, tokens, address spaces, predication
├── sass_sm<arch>_int.sinc    # Integer: MOV, IADD3, IMAD, ISETP, LOP3, SHF, LEA, SEL
├── sass_sm<arch>_float.sinc  # Float: FADD, FMUL, FFMA, FSETP, MUFU, DFMA, DMUL, DADD, DSETP
├── sass_sm<arch>_memory.sinc # Memory: LDG, STG, LDS, STS, LDC, ULDC, S2R
├── sass_sm<arch>_control.sinc# Control: BRA, EXIT, CALL, RET, NOP, BAR, BSSY, BSYNC
├── sass_sm<arch>_misc.sinc   # Misc: VOTE, SHFL, ATOM, RED, REDUX, POPC
├── sass_sm<arch>_{volta,turing,hopper,blackwell}.sinc  # Architecture-specific additions
├── sass_gen_sm<arch>*.sinc   # Probe-derived constructors (tools/probe)
├── sass_pascal_*.sinc        # 64-bit encoding (Maxwell and Pascal)
└── sass_{base,int,...}.sinc  # Shared originals of the per-architecture copies
                              #   (not compiled directly)

src/main/java/
├── sass/
│   ├── CubinLoader.java        # Custom ELF loader (section-based, handles VirtAddr 0 + fatbin)
│   ├── FatbinLoader.java       # Fatbin container parser and cubin extractor
│   └── CubinAnalyzer.java      # Post-load kernel metadata analysis
└── ghidra/app/util/bin/format/elf/
    ├── extend/CUDA_ElfExtension.java           # ELF extension for EM_CUDA
    └── relocation/CUDA_ElfRelocationHandler.java  # Handles CUDA relocations

scripts/
├── AnalyzeGPU.java             # Runs all analysis scripts in sequence
├── AnnotateDivergence.java     # BSSY/BSYNC region marking, predicated branches
├── AnnotateShuffles.java       # Warp shuffle annotations, reduction detection
├── AnalyzeMemoryPatterns.java  # Global/shared/local classification, coalescing
├── InferParamTypes.java        # Heuristic parameter type inference
├── AnnotateTensorOps.java      # HMMA/IMMA/HFMA2 tensor core annotations
├── extract_fatbin.py           # Extract cubins from fatbin files
└── ...                         # Additional utility scripts
```

## Instruction Coverage

The tables in this section report **decode rate** -- the share of instructions that
produce a decode rather than an unknown opcode. That is a coverage measure, not a
correctness one: a constructor with the wrong operands or the wrong semantics still
decodes. For correctness, see the operand-level agreement figures in
[docs/ACCURACY.md](docs/ACCURACY.md).

### Test kernels (sm_80)

Compiled with `nvcc --gpu-architecture=sm_80`:

| Kernel | Description | Instructions | Decode Rate |
|--------|-------------|-------------|-------------|
| matmul | Matrix multiply with loop unrolling | 197 | 100% |
| fp64_math | Double precision sqrt, fma, division | 305 | 100% |
| branch_heavy | Nested conditionals, switch patterns | 92 | 100% |
| tiled_matmul | Shared memory tiled matmul | 92 | 100% |
| atomic_histogram | atomicAdd, atomicMax, atomicCAS | 64 | 100% |
| warp_reduce | \_\_shfl_down_sync, \_\_ballot_sync | 45 | 100% |
| shared_reduce | Shared memory reduction with barriers | 35 | 100% |
| simple_add | Element-wise vector addition | 16 | 100% |
| saxpy | BLAS-style a*x+y | 15 | 100% |
| **Total** | | **861** | **100%** |

## Known Limitations

- **Fatbin requires extraction** — `.fatbin` files must be extracted to `.cubin` first via `extract_fatbin.py` or `FatbinLoader.java` (Ghidra's extension discovery doesn't auto-detect non-ELF files in headless mode; GUI import may work directly)
- **Constant buffer offsets** — displayed as raw field values (multiply by 4 for byte offset)
- **Decompiler types** — kernel parameters may show as `int` instead of `float*`; address casts from 32→64-bit widening are visible in decompiler output
- **Bit-level fidelity for non-sm_80 architectures** — Volta/Turing/Hopper/Blackwell/Pascal grammars are best-effort from public RE sources (CuAssembler, MaxAs, PTX ISA docs). Common opcodes share the sm_80 encoding and decode correctly, but architecture-specific instructions (HMMA shape variants, IMMA, TMA, wgmma, tcgen05, FP8/FP6/FP4) are marked **needs verification** in the `.sinc` files until diffed against ground-truth `nvdisasm` output. Test layers, in order of strictness: `tests/test_synth_grammars.py` (grammar self-consistency, every constructor exercised), `tests/test_real_cubin_decode.py` (regression budget on real nvcc-emitted cubins for every supported SM), `tests/test_decompile_snapshots.py` (decompiler-output golden snapshots), and the CI `test-real-cubins` matrix (compiles fresh cubins via Docker, asserts 0 UNKNOWN). **Real-cubin decode**: the repository's own kernels decode with zero UNKNOWN on every architecture (`test/cuda/unknown_baseline.txt`); the third-party Pascal and Turing fixtures carry the per-cubin UNKNOWN budgets recorded in `tests/decode_baseline.json`
- **Pascal sub-op decoding** — ISETP/FSETP/DSETP/LOP/MUFU expose generic constructors rather than per-comparison/per-mode variants, because the bit-level mapping of the sub-op selector is undocumented for Pascal
- **Pascal (sm_60/61/62) accuracy is not re-measured** — the test kernels
  decode with zero UNKNOWN (`test/cuda/unknown_baseline.txt` pins their
  instruction floors), but operand agreement with `nvdisasm` was last measured
  at 90% and is not part of the Volta-and-later figures above.
- **Everything from Volta onward decodes its whole corpus cleanly** — sm_70,
  sm_72, sm_75, sm_80, sm_86, sm_89, sm_90, sm_100 and sm_120 all reach zero
  UNKNOWN across every test kernel.
- **Kepler and earlier unsupported** — pre-sm_50 cubins are rejected by the loader. Maxwell (sm_50/52/53) has only probe-derived constructors, whose p-code is a generic data-flow body rather than hand-written semantics

## References

- [NVIDIA CUDA Binary Utilities](https://docs.nvidia.com/cuda/cuda-binary-utilities/)
- [CuAssembler](https://github.com/cloudcores/CuAssembler) — SASS encoding reference
- [AmpItUp](https://handmade.network/p/691/ampitup/blog/p/9034-iadd3_binary_encoding_breakdown) — Ampere encoding analysis
- [Ghidra SLEIGH Documentation](https://ghidra.re/ghidra_docs/languages/html/sleigh.html)

## Licence

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.

Free for academic, personal, and open-source use: use it, modify it, and
redistribute it, provided you release your changes under the same licence.
This includes running it as a network service — the AGPL's section 13 applies.

If you cannot or do not wish to comply with the AGPL — for example, to use
this module inside a proprietary product — a separate commercial licence is
available. Contact the copyright holder at cwright7101@gmail.com or via
https://github.com/cwright7101.

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Note that
contributors are asked to grant an additional licensing right so that the
commercial option above can continue to be offered.
