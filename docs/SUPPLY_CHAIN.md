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

### Build Reproducibility

Builds are reproducible given the same inputs:

- Same source commit
- Same Ghidra SDK version
- Same Java compiler version

The Gradle build uses Ghidra's official `ghidra.gradle` build script, which
ensures consistent compilation settings across all Ghidra extensions.

---

## 2. Dependency Analysis

### Runtime Dependencies: ZERO

The ghidra-cuda extension has **no runtime dependencies** beyond the Ghidra
platform itself. At runtime, the extension uses only:

| Component       | Role                  | Source                      |
| --------------- | --------------------- | --------------------------- |
| Ghidra API      | Host platform         | Already installed on system |
| Java Runtime    | Execution environment | Already installed on system |

There are no JAR files bundled in the extension. No libraries are downloaded
at runtime. No package manager repositories are contacted.

### Build-Time Dependencies

The following are required only during the build process and are not included
in the final artifact:

| Dependency     | Version        | Source                          | Purpose                    |
| -------------- | -------------- | ------------------------------- | -------------------------- |
| Java (JDK)     | 21 (Temurin)   | Eclipse Adoptium                | Java compiler              |
| Gradle         | 8.x            | gradle.org                      | Build automation           |
| Ghidra SDK     | 12.0.4         | ghidra-sre.org (NSA)           | Compile-time API classes   |

**Note:** Gradle resolves zero dependencies from Maven Central, npm, PyPI, or
any other package registry. The only compile-time classpath entries are JAR
files from the local Ghidra installation.

### Development/Test Dependencies (Optional)

These are used only for testing and development, never in production:

| Dependency       | Purpose                                    |
| ---------------- | ------------------------------------------ |
| NVIDIA CUDA SDK  | Compiling test cubins (Docker-based)       |
| Python 3         | Utility scripts (extract_fatbin.py, etc.)  |
| nvdisasm         | Generating ground-truth disassembly        |

---

## 3. Source Code Provenance

### Repository

All source code is contained in a single Git repository with full version
history.

| Property          | Value                                          |
| ----------------- | ---------------------------------------------- |
| Repository        | https://github.com/cwright7101/ghidra-cuda          |
| Git submodules    | None                                           |
| Vendored code     | None                                           |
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

---

## 4. Package Manager Usage: NONE

This project does not use any package manager that pulls dependencies from
external registries at build time or runtime.

| Package Manager | Used? | Notes                                         |
| --------------- | ----- | --------------------------------------------- |
| Maven Central   | No    | Gradle build does not declare Maven dependencies |
| npm             | No    | No JavaScript components                      |
| PyPI / pip      | No    | Python scripts use only standard library      |
| NuGet           | No    | No .NET components                            |
| Cargo           | No    | No Rust components                            |
| Go modules      | No    | No Go components                              |

---

## 5. CI/CD Pipeline

### Build Verification

CI performs the following on every commit and pull request:

1. **Compile Sleigh definitions** -- validates instruction specifications
2. **Compile Java source** -- builds loader, analyzer, and script classes
3. **Build extension ZIP** -- produces the installable artifact
4. **Run headless tests** -- imports test cubins and verifies disassembly

### Security Scanning

CI includes the following security checks:

- Static analysis of Java source code
- Dependency verification (confirms zero external dependencies)
- Build artifact checksum generation (SHA-256)

### Provenance Attestations

CI produces the following supply chain artifacts:

| Artifact                    | Format         | Purpose                              |
| --------------------------- | -------------- | ------------------------------------ |
| SLSA Provenance             | in-toto v1     | Build provenance attestation         |
| SBOM                        | CycloneDX JSON | Software bill of materials           |
| Build checksums             | SHA-256        | Artifact integrity verification      |

### SLSA Compliance Level

The build process targets **SLSA Level 2**:

- **Source:** Version controlled in Git with full history
- **Build:** Automated CI build from source
- **Provenance:** Automatically generated, signed attestation
- **Dependencies:** Zero external runtime dependencies

---

## 6. Artifact Verification

### Verifying a Release

To verify the integrity of a ghidra-cuda release artifact:

1. **Download** the extension ZIP and its corresponding SHA-256 checksum file
2. **Verify checksum:**
   ```bash
   sha256sum -c ghidra-cuda-<version>.zip.sha256
   ```
3. **Verify provenance** (if SLSA attestation is available):
   ```bash
   slsa-verifier verify-artifact ghidra-cuda-<version>.zip \
       --provenance-path provenance.intoto.jsonl \
       --source-uri github.com/cwright7101/ghidra-cuda
   ```

### Building from Source

The most authoritative verification is to build from source and compare:

```bash
git clone https://github.com/cwright7101/ghidra-cuda.git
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
| Code from external sources   | NONE         | 100% original code in repository    |
| Git submodules               | NONE         | Single self-contained repository    |
| Pre-built binaries in repo   | NONE         | All binaries built from source      |
| Network access at runtime    | NONE         | Fully offline operation             |
| Auto-update mechanism        | NONE         | Manual installation only            |

**Supply chain risk assessment: MINIMAL.** The absence of external dependencies
and package manager usage eliminates the most common supply chain attack vectors
(dependency confusion, typosquatting, compromised packages).
