# ghidra-sass

A Ghidra processor module for disassembling and decompiling NVIDIA SASS (GPU machine code) from CUDA binary (cubin) and fatbin files.

Supports **sm_80** (Ampere), **sm_86** (Ampere), **sm_89** (Ada Lovelace), and **sm_90** (Hopper).

## Features

- **Automatic cubin loading** — drag and drop `.cubin` files into Ghidra; no preprocessing needed
- **Fatbin support** — extract cubins from `.fatbin` files via `extract_fatbin.py`
- **~160 unique opcodes** — integer, FP32, FP64, memory, control flow, atomics, warp primitives, conversions
- **Predication semantics** — `@Px`/`@!Px` conditional execution modeled in P-code
- **Decompiler output** — produces readable C-like pseudocode with GPU register names, constant memory references, barrier calls, and loop structures
- **Constant buffer decoding** — `c[0x0][offset]` operands displayed and traced through constmem space
- **GPU address spaces** — global, shared, constant memory modeled separately
- **Custom cubin loader** — handles CUDA ELF files with overlapping LOAD segments at VirtAddr 0

## Installation

### Build from source

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra
gradle buildExtension
```

This produces `dist/ghidra_<version>_ghidra-sass.zip`.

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
    nvidia/cuda:12.6.3-devel-ubuntu22.04 \
    bash /workspace/compile_all.sh
```

## Decompiler Output

The decompiler produces readable pseudocode for CUDA kernels. Example output for `saxpy` (`y[i] = a * x[i] + y[i]`):

```c
void saxpy(int *param_1) {
  int iVar2;
  int in_SR_TID_X;
  int in_SR_CTAID_X;

  iVar2 = in_SR_CTAID_X * _UNK_constmem_00000000 + in_SR_TID_X;
  if (DAT_constmem_00000160 <= iVar2) {
    return;
  }
  // ... FMA: a * x[i] + y[i]
  *(float *)(...) = *(float *)(...) * DAT_constmem_00000164 + *(float *)(...);
  return;
}
```

- `in_SR_CTAID_X` / `in_SR_TID_X` — blockIdx.x / threadIdx.x
- `DAT_constmem_*` — kernel parameters from constant bank 0
- `BarrierSync()` — \_\_syncthreads()
- GPU-specific ops shown as named pcodeops (Hfma2, ShflSync, VoteAny, etc.)

## Architecture

```
data/languages/
├── sass_base.sinc       # Registers, tokens, address spaces, predication
├── sass_int.sinc        # Integer: MOV, IADD3, IMAD, ISETP, LOP3, SHF, LEA, SEL
├── sass_float.sinc      # Float: FADD, FMUL, FFMA, FSETP, MUFU, DFMA, DMUL, DADD, DSETP
├── sass_memory.sinc     # Memory: LDG, STG, LDS, STS, LDC, ULDC, S2R
├── sass_control.sinc    # Control: BRA, EXIT, CALL, RET, NOP, BAR, BSSY, BSYNC
├── sass_misc.sinc       # Misc: VOTE, SHFL, ATOM, RED, REDUX, POPC
└── sass_sm80.slaspec    # Main spec (includes all .sinc files)

src/main/java/
├── sass/
│   ├── CubinLoader.java        # Custom ELF loader (section-based, handles VirtAddr 0 + fatbin)
│   ├── FatbinLoader.java       # Fatbin container parser and cubin extractor
│   └── CubinAnalyzer.java      # Post-load kernel metadata analysis
└── ghidra/app/util/bin/format/elf/
    ├── extend/CUDA_ElfExtension.java           # ELF extension for EM_CUDA
    └── relocation/CUDA_ElfRelocationHandler.java  # Handles CUDA relocations
```

## Instruction Coverage

Tested against 9 real sm_80 cubins compiled with `nvcc --gpu-architecture=sm_80`:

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

- **Fatbin requires extraction** — `.fatbin` files must be extracted to `.cubin` first via `extract_fatbin.py` (Ghidra's extension discovery doesn't auto-detect non-ELF files in headless mode; GUI import may work directly)
- **Constant buffer offsets** — displayed as raw field values (multiply by 4 for byte offset)
- **Operand accuracy** — some niche instructions (HFMA2, ULDC) show approximate operands
- **Decompiler types** — kernel parameters show as `int` instead of `float*`; address casts from 32→64 bit widening are visible
- **sm_100 (Blackwell)** — not yet supported (may share most opcodes with sm_90)

## References

- [NVIDIA CUDA Binary Utilities](https://docs.nvidia.com/cuda/cuda-binary-utilities/)
- [CuAssembler](https://github.com/cloudcores/CuAssembler) — SASS encoding reference
- [AmpItUp](https://handmade.network/p/691/ampitup/blog/p/9034-iadd3_binary_encoding_breakdown) — Ampere encoding analysis
- [Ghidra SLEIGH Documentation](https://ghidra.re/courses/languages/html/sleigh.html)

## License

Apache License 2.0
