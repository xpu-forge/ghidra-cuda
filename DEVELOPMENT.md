# Development Guide

## Project Overview

Ghidra processor module for NVIDIA SASS (Maxwell through Blackwell) GPU instruction disassembly and decompilation. Loads CUDA binary (cubin) and fatbin ELF files and provides SLEIGH-based instruction decoding with P-code semantics.

## Build & Test

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_<version>_PUBLIC   # your Ghidra install
export JAVA_HOME=/path/to/jdk-21                            # a JDK 21 or later
export PATH="$JAVA_HOME/bin:$PATH"

# Build extension ZIP
gradle buildExtension

# Compile Sleigh only
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages

# Compile Java only
javac -proc:none -d build/classes \
    -cp "$(find $GHIDRA_INSTALL_DIR -name '*.jar' | tr '\n' ':')" \
    src/main/java/ghidra/app/util/bin/format/elf/extend/CUDA_ElfExtension.java \
    src/main/java/ghidra/app/util/bin/format/elf/relocation/CUDA_ElfRelocationHandler.java \
    src/main/java/sass/CubinLoader.java \
    src/main/java/sass/CubinAnalyzer.java \
    src/main/java/sass/FatbinLoader.java

# Headless test (after installing extension)
$GHIDRA_INSTALL_DIR/support/analyzeHeadless /tmp/test_project Test \
    -import test/cubins/saxpy_sm80.cubin \
    -processor "SASS:LE:64:sm_80" -cspec nvcc \
    -scriptPath scripts -postScript DecompToFile.java

# Compile new CUDA test programs (requires Docker)
docker run --rm --platform linux/amd64 \
    -v $(pwd)/test/cuda:/workspace \
    nvidia/cuda:13.5.0-devel-ubuntu22.04 \
    bash /workspace/compile_all.sh
```

## Key Architecture Decisions

- **CubinLoader** (section-based) takes priority over Ghidra's ELF loader for EM_CUDA files. This avoids the VirtAddr 0 overlap crash in Ghidra's ELF segment processing.
- **FatbinLoader** detects standalone `.fatbin` files (magic `0xBA55ED50`) and host executables with an `.nv_fatbin` section, selects the best SM match from the embedded cubins, and loads it using the same section-based approach as CubinLoader.
- **`const` is a reserved word** in Sleigh — constant memory address space is named `constmem`.
- **Predicate guard** field `pred_guard` is attached to register variables, so a raw copy `pred_guard_raw` exists for pattern matching comparisons.
- **cbuf instruction variants** have their addend register in `hi64[7:0]` (`hi_rs`), not in the lo64 register fields.
- **Predicate destination** for ISETP/FSETP/DSETP is at `hi64[19:17]` (`hi_pd`), not lo64.
- **Comparison type** for SETP instructions is at `hi64[14:12]` (`hi_cmp`), displayed via `attach names` on `hi_cmp_disp`.
- **BRA/CALL offset** is a signed 32-bit byte offset relative to `inst_next`, in lo64 bits [63:32].
- **cbuf offset display** shows raw field value (actual byte offset = displayed value * 4). Sleigh display sections cannot compute expressions.
- **64-bit register pairs** (`R0_64`, `R2_64`, etc.) overlay the corresponding 32-bit register pairs for instructions that require wide operands: `IMAD.WIDE`, `LDG`, `STG`. The high half register is implicitly `Rn+1`.
- **Special registers** use CUDA names (`threadIdx_x`, `blockIdx_x`, `blockDim_x`, etc.) rather than the hardware SR_* names, to match nvdisasm output and aid readability.
- **`addr64` sub-table** uses computed register access for 64-bit addresses: the base address is formed from a register pair and an immediate offset, avoiding the need to hard-code every register combination.
- **`cbuf_src` sub-table** displays the constant buffer index and offset, and exports the loaded value so callers can use it directly as a source operand.
- **`hi_pd` at `hi64[19:17]`** is the predicate destination field used by ISETP/FSETP/DSETP and similar compare-and-set instructions.
- **`hi_rs` at `hi64[7:0]`** is the cbuf addend register field; it is separate from the lo64 source register fields and only present in cbuf variants.

## File Layout

- `data/languages/*.sinc` — Sleigh instruction definitions (the core of the module)
- `data/languages/sass_base.sinc` — Tokens, registers, address spaces, sub-tables (edit this for new fields)
- `data/languages/sass_sm80.slaspec` — Top-level spec that includes all .sinc files
- `src/main/java/sass/CubinLoader.java` — Custom ELF loader for cubin files
- `src/main/java/sass/CubinAnalyzer.java` — Post-load .nv.info section parser
- `src/main/java/sass/FatbinLoader.java` — Loader for fatbin containers (standalone and host-embedded)
- `scripts/DecompToFile.java` — Headless script: decompiles all functions, writes output to a file
- `scripts/DecompileTest.java` — Interactive decompile test script
- `scripts/DumpUnknown.java` — Finds all UNKNOWN instructions, tallies them by opcode, writes to `/tmp/ghidra_unknown.txt`; used when hunting for missing opcode coverage
- `scripts/PrintDisassembly.java` — Prints disassembly listing to console
- `scripts/AnalyzeGPU.java` — Runs all GPU-specific analysis scripts in sequence
- `scripts/AnalyzeMemoryPatterns.java` — Classifies memory access patterns (coalesced, strided, shared, local)
- `scripts/AnnotateDivergence.java` — Marks divergence regions (BSSY/BSYNC pairs), predicated branches, and BREAK instructions
- `scripts/AnnotateShuffles.java` — Annotates warp shuffle instructions and detects reduction patterns
- `scripts/AnnotateTensorOps.java` — Annotates tensor core operations (HMMA, IMMA, HFMA2, HADD2)
- `scripts/InferParamTypes.java` — Heuristic type inference for kernel parameters via constmem usage
- `scripts/extract_fatbin.py` — Python tool to extract cubins from a `.fatbin` file; use `--list` to enumerate embedded SM versions, `--sm` to select one
- `scripts/analyze_encodings.py` — Parses `cuobjdump -sass` output to build an instruction encoding database
- `scripts/generate_test_corpus.py` — Generates test CUDA programs and compiles them to cubins; falls back to synthetic ELF if nvcc is unavailable
- `scripts/prep_cubin.py` — Utility to prepare a cubin for import
- `scripts/validate_sleigh.sh` — Shell script to validate Sleigh definitions
- `test/cuda/*.cu` — CUDA source files for test kernels
- `test/cuda/*_sm80.sass` — nvdisasm output (ground truth for opcode validation)
- `test/cubins/*_sm80.cubin` — Compiled test cubins

## Adding New Opcodes

1. Find the opcode in `test/cuda/<kernel>_sm80.sass` (nvdisasm output)
2. Extract `lo64 & 0xFFF` for the opcode value
3. Add constructor to the appropriate `.sinc` file
4. Include `pred_exec` in the pattern and `build pred_exec;` as first semantic statement
5. For cbuf variants: use `cbuf_src` sub-table and `hi_rs` for addend register
6. Compile: `$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages`
7. Run `DumpUnknown.java` in headless mode with `-scriptPath scripts` (or from the Script Manager after adding `scripts/` to its script directories) to get a ranked list of still-missing opcodes and confirm coverage improved
8. Test: run headless import and check for UNKNOWN instructions

## GPU Analysis Scripts

These Ghidra scripts (in `scripts/`) provide CUDA-specific analysis on top of the base disassembly. The extension zip installs the analysis scripts (`AnalyzeGPU` and the five it runs) as the extension's `ghidra_scripts/`, so once the extension is installed they appear in the Ghidra Script Manager. Headless, run them from the checkout with `-scriptPath scripts`, as below. The other scripts in `scripts/` (`DumpUnknown.java` and the like) are development helpers and are not in the zip.

### Running headless

```bash
$GHIDRA_INSTALL_DIR/support/analyzeHeadless /tmp/test_project Test \
    -import test/cubins/saxpy_sm80.cubin \
    -processor "SASS:LE:64:sm_80" -cspec nvcc \
    -scriptPath scripts \
    -postScript AnalyzeGPU.java        # runs all analysis passes
    # or individual scripts:
    -postScript DumpUnknown.java       # tally unrecognised opcodes
    -postScript AnnotateDivergence.java
    -postScript AnnotateShuffles.java
    -postScript AnnotateTensorOps.java
    -postScript AnalyzeMemoryPatterns.java
    -postScript InferParamTypes.java
```

### Python utilities

```bash
# List SM versions embedded in a fatbin
python3 scripts/extract_fatbin.py host_binary.fatbin --list

# Extract a specific SM version
python3 scripts/extract_fatbin.py host_binary.fatbin --sm 80 -o out.cubin

# Build encoding database from cuobjdump output
cuobjdump -sass test/cubins/saxpy_sm80.cubin > /tmp/saxpy.sass
python3 scripts/analyze_encodings.py /tmp/saxpy.sass

# Generate and compile synthetic test corpus (no GPU required)
python3 scripts/generate_test_corpus.py
```
