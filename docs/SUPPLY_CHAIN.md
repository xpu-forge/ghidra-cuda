# Supply Chain Provenance Documentation

## Document Information

| Field              | Value                                              |
| ------------------ | -------------------------------------------------- |
| System Name        | ghidra-cuda (NVIDIA SASS Processor Module)         |
| Author             | Christopher Wright                                 |
| Classification     | UNCLASSIFIED                                       |

---

## 1. Build Process Overview

The ghidra-cuda extension is built from source using a single-step build
process with no external runtime dependencies.

```
Source Code (.java, .sinc, .slaspec)
        |
        v
  Gradle buildExtension
  (uses Ghidra SDK compile-only)
        |
        v
  Ghidra Extension ZIP
  (installable artifact)
```

### Build Command

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra
gradle buildExtension
```

### Build Output

The build produces a single artifact:

- `dist/ghidra_<version>_PUBLIC_<date>_ghidra-cuda.zip` -- installable
  Ghidra extension archive

### Rebuilding from a Tag

A release can be rebuilt from its tag with the same inputs:

- Same source commit
- Same Ghidra SDK version
- Same Java compiler version

The Gradle build uses Ghidra's official `ghidra.gradle` build script, which
applies the same compilation settings to every Ghidra extension. The rebuilt
zip is not byte-identical to the released one: its name carries the build date
and the archive keeps file timestamps. Nothing checks reproducibility.

---

## 2. Dependency Analysis

### Runtime Dependencies: ZERO

The ghidra-cuda extension has **no runtime dependencies** beyond the Ghidra
platform itself. At runtime, the extension uses only:

| Component       | Role                  | Source                      |
| --------------- | --------------------- | --------------------------- |
| Ghidra API      | Host platform         | Already installed on system |
| Java Runtime    | Execution environment | Already installed on system |

The extension bundles only its own JAR (`lib/ghidra-cuda.jar`); there are no
third-party JAR files in it. No libraries are downloaded at runtime. No package
manager repositories are contacted.

### Build-Time Dependencies

The following are required only during the build process and are not included
in the final artifact:

| Dependency     | Version        | Source                          | Purpose                    |
| -------------- | -------------- | ------------------------------- | -------------------------- |
| Java (JDK)     | 21 (Temurin); 25 for the Ghidra 12.2 release build | Eclipse Adoptium | Java compiler |
| Gradle         | 8.x            | gradle.org                      | Build automation           |
| Ghidra SDK     | 12.1.3 in CI; 12.1.3 and 12.2 in the release workflow | github.com/NationalSecurityAgency/ghidra | Compile-time API classes |

**Note:** Gradle resolves zero dependencies from Maven Central, npm, PyPI, or
any other package registry. The only compile-time classpath entries are JAR
files from the local Ghidra installation.

### Development/Test Dependencies (Optional)

These are used only for testing and development, never in production:

| Dependency       | Purpose                                    |
| ---------------- | ------------------------------------------ |
| NVIDIA CUDA SDK  | Compiling test cubins (Docker-based)       |
| Python 3         | Utility scripts (extract_fatbin.py, etc.)  |
| pytest           | Test runner                                |
| gpu-extract      | Container round trip (`scripts/gpu_extract_decode.py` only) |
| nvdisasm         | Generating ground-truth disassembly        |

---

## 3. Source Code Provenance

### Repository

All source code is contained in a single Git repository with full version
history.

| Property          | Value                                          |
| ----------------- | ---------------------------------------------- |
| Repository        | https://github.com/xpu-forge/ghidra-cuda          |
| Git submodules    | None                                           |
| Vendored code     | None. Five third-party MIT-licensed test cubins are committed under `test/cubins/` (see `test/cubins/THIRD_PARTY_LICENSES.md`); they are test fixtures, not code |
| Generated code    | Sleigh compiler output (generated at build time from .sinc/.slaspec sources) |
| External patches  | None                                           |

### Source Composition

| Language   | File Types          | Purpose                           |
| ---------- | ------------------- | --------------------------------- |
| Sleigh     | .sinc, .slaspec     | Instruction definitions (core)    |
| Java       | .java               | Loaders, analyzers, scripts       |
| Python     | .py                 | Utility and analysis scripts      |
| Shell      | .sh                 | Build and validation helpers      |
| CUDA C     | .cu                 | Test kernel source (test only)    |

### Committed binaries

`test/cubins/` and `test/cuda/` hold compiled test cubins and fatbins. Most are
`nvcc` output of the kernels in `test/cuda/`; five come from the MIT-licensed
projects listed in `test/cubins/THIRD_PARTY_LICENSES.md`. None of them is part
of the installed extension.

---

## 4. Package Manager Usage: NONE

This project does not use any package manager that pulls dependencies from
external registries at build time or runtime.

| Package Manager | Used? | Notes                                         |
| --------------- | ----- | --------------------------------------------- |
| Maven Central   | No    | Gradle build does not declare Maven dependencies |
| npm             | No    | No JavaScript components                      |
| PyPI / pip      | Tests and tooling only | The extension needs no Python. The test suite needs `pytest`, and `scripts/gpu_extract_decode.py` needs `gpu-extract` |
| NuGet           | No    | No .NET components                            |
| Cargo           | No    | No Rust components                            |
| Go modules      | No    | No Go components                              |

---

## 5. CI/CD Pipeline

### Build Verification

CI (`.github/workflows/ci.yml`) performs the following on every push to `main`
and every pull request:

1. **Compile Sleigh definitions** -- validates instruction specifications
2. **Compile Java source** -- builds loader, analyzer, and script classes
3. **Build extension ZIP** -- produces the installable artifact
4. **Run headless tests** -- imports test cubins and checks their decode
   against the committed baselines (`tests/test_real_cubin_decode.py`,
   `tests/test_loader_arch.py`, `tests/test_synth_grammars.py`, and the
   fresh-compile `test-real-cubins` matrix). The decompiler snapshot tests are
   opt-in (`RUN_DECOMPILE_SNAPSHOTS=1`) and are skipped in CI.

### Security Scanning

CI includes the following security checks:

- Trivy filesystem scan (reported, not gating: `exit-code: 0`)
- Bandit over `scripts/`
- TruffleHog secret scan over the full git history

Every GitHub Action used by the workflows is pinned by commit SHA, with the
release it corresponds to in a comment, and the TruffleHog scanner image is
pinned to a version. Python tools installed with `pip` in CI (`bandit`,
`pytest`) and the runner's Gradle are not pinned.

### Release Artifacts

The release workflow (`.github/workflows/release.yml`) produces:

| Artifact                    | Format         | Purpose                              |
| --------------------------- | -------------- | ------------------------------------ |
| Extension ZIPs              | Ghidra extension | Installable artifact; one built against Ghidra 12.1.3 and one against Ghidra 12.2 |
| SBOM                        | CycloneDX JSON | Software bill of materials           |
| `SHA256SUMS`                | SHA-256        | Artifact integrity verification      |

When the repository is public, the release workflow also requests a GitHub
build-provenance attestation for the ZIP. Tags up to and including v1.0.1
have no published release; v1.0.2 is the first release built by this
workflow. The release text is the notes file for the tag in
`docs/release-notes/`; the workflow refuses to release a tag without one.

---

## 6. Artifact Verification

### Verifying a Release

To verify the integrity of a ghidra-cuda release artifact:

1. **Download** the extension ZIP and the release's `SHA256SUMS` file
2. **Verify checksum:**
   ```bash
   sha256sum -c --ignore-missing SHA256SUMS
   ```
3. **Verify provenance** (only for a release that carries an attestation):
   ```bash
   gh attestation verify <extension>.zip --repo xpu-forge/ghidra-cuda
   ```

### Building from Source

The most authoritative verification is to build from source and compare:

```bash
git clone https://github.com/xpu-forge/ghidra-cuda.git
cd ghidra-cuda
git checkout <release-tag>
export GHIDRA_INSTALL_DIR=/path/to/ghidra
gradle buildExtension
```

---

## 7. Supply Chain Risk Summary

| Risk Factor                  | Status       | Notes                               |
| ---------------------------- | ------------ | ----------------------------------- |
| External runtime deps        | NONE         | Zero dependencies beyond Ghidra     |
| External build deps (registry) | NONE       | No Maven/npm/pip downloads          |
| Git submodules               | NONE         | Single self-contained repository    |
| Pre-built binaries in repo   | TEST ONLY    | Test cubins under `test/`; five are third-party (MIT), none ship in the extension |
| Network access at runtime    | NONE         | Fully offline operation             |
| Auto-update mechanism        | NONE         | Manual installation only            |

**Supply chain risk assessment: MINIMAL.** The absence of external dependencies
and package manager usage eliminates the most common supply chain attack vectors
(dependency confusion, typosquatting, compromised packages).
