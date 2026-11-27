#!/usr/bin/env python3
"""
Generate a CycloneDX 1.5 SBOM for ghidra-cuda.

Enumerates all runtime, compile-time, build, test, and CI dependencies.
Output: CycloneDX JSON to stdout or file.

Usage:
    python3 scripts/generate_sbom.py > sbom.cdx.json
    python3 scripts/generate_sbom.py -o dist/sbom.cdx.json
    python3 scripts/generate_sbom.py --version 1.0.2 -o dist/sbom.cdx.json

Without --version the version is read from the repository's git tags
(`git describe --tags --match 'v*'`, leading "v" dropped). A checkout with
no reachable tag gets "0.0.0+g<short commit>".
"""

import argparse
import json
import subprocess  # nosec B404
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LICENSE_ID = "AGPL-3.0-or-later"
PURL_BASE = "pkg:github/xpu-forge/ghidra-cuda"


def _git(*args):
    """Run git in the repository root; return stripped stdout or None.

    Only git is run, with a fixed argument list and no shell.
    """
    try:
        out = subprocess.run(  # nosec B603 B607
            ["git", *args],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() or None


def repo_version():
    """Version of this checkout, derived from its git tags."""
    described = _git("describe", "--tags", "--match", "v*")
    if described:
        return described[1:] if described.startswith("v") else described
    sha = _git("rev-parse", "--short", "HEAD")
    return f"0.0.0+g{sha}" if sha else "0.0.0"


def build_sbom(version):
    """Build the complete SBOM structure."""
    components = []

    # ─── Compile-time: Ghidra framework JARs (required to build) ───
    ghidra_framework = [
        ("Generic", "Ghidra core utilities"),
        ("Utility", "Ghidra utility classes"),
        ("SoftwareModeling", "Ghidra program model and Sleigh engine"),
        ("DB", "Ghidra database layer"),
        ("Docking", "Ghidra docking framework"),
        ("Project", "Ghidra project management"),
        ("Help", "Ghidra help system"),
        ("Gui", "Ghidra GUI framework"),
    ]
    for name, desc in ghidra_framework:
        components.append(
            {
                "type": "framework",
                "group": "ghidra.framework",
                "name": name,
                "description": desc,
                "scope": "required",
                "purl": f"pkg:github/NationalSecurityAgency/ghidra#Ghidra/Framework/{name}",
            }
        )

    # ─── Compile-time: Ghidra feature JARs ───
    ghidra_features = [
        ("Base", "Ghidra base features including ELF loader and analysis"),
        ("Decompiler", "Ghidra decompiler engine"),
    ]
    for name, desc in ghidra_features:
        components.append(
            {
                "type": "framework",
                "group": "ghidra.features",
                "name": name,
                "description": desc,
                "scope": "required",
                "purl": f"pkg:github/NationalSecurityAgency/ghidra#Ghidra/Features/{name}",
            }
        )

    # ─── Compile-time: Third-party JARs bundled with Ghidra ───
    # These are transitive dependencies — we don't import them directly
    # but they're on the compile classpath via Ghidra
    ghidra_third_party = [
        ("org.apache.commons", "commons-lang3", "3.20.0", "Apache Commons Lang"),
        (
            "org.apache.commons",
            "commons-collections4",
            "4.1",
            "Apache Commons Collections",
        ),
        ("org.apache.commons", "commons-io", "2.19.0", "Apache Commons IO"),
        ("org.apache.commons", "commons-compress", "1.27.1", "Apache Commons Compress"),
        ("org.apache.commons", "commons-text", "1.10.0", "Apache Commons Text"),
        ("org.apache.commons", "commons-codec", "1.18.0", "Apache Commons Codec"),
        ("com.google.guava", "guava", "32.1.3-jre", "Google Guava"),
        ("com.google.code.gson", "gson", "2.9.0", "Google Gson JSON"),
        ("org.apache.logging.log4j", "log4j-api", "2.25.3", "Apache Log4j API"),
        ("org.apache.logging.log4j", "log4j-core", "2.25.3", "Apache Log4j Core"),
        ("org.ow2.asm", "asm", "9.7.1", "ASM bytecode framework"),
        ("org.bouncycastle", "bcprov-jdk18on", "1.80", "Bouncy Castle crypto provider"),
        ("org.bouncycastle", "bcpkix-jdk18on", "1.80", "Bouncy Castle PKIX"),
        ("net.java.dev.jna", "jna", "5.14.0", "Java Native Access"),
        ("com.google.protobuf", "protobuf-java", "4.31.0", "Protocol Buffers"),
        ("com.h2database", "h2", "2.2.220", "H2 Database Engine"),
        ("org.tukaani", "xz", "1.9", "XZ compression"),
    ]
    for group, name, ver, desc in ghidra_third_party:
        components.append(
            {
                "type": "library",
                "group": group,
                "name": name,
                "version": ver,
                "description": f"{desc} (transitive via Ghidra, compile-time only)",
                "scope": "optional",
                "purl": f"pkg:maven/{group}/{name}@{ver}",
            }
        )

    # ─── Runtime: Python standard library (no third-party packages) ───
    python_stdlib = [
        "argparse",
        "collections",
        "os",
        "re",
        "struct",
        "subprocess",
        "sys",
        "tempfile",
    ]
    components.append(
        {
            "type": "platform",
            "name": "CPython",
            "version": "3.9+",
            "description": "Python interpreter (scripts use standard library modules: "
            + ", ".join(python_stdlib)
            + "; scripts/gpu_extract_decode.py also needs the gpu-extract package)",
            "scope": "optional",
            "purl": "pkg:generic/python@3.9",
        }
    )

    # ─── Build tools ───
    components.append(
        {
            "type": "application",
            "name": "Gradle",
            "version": "8.5+",
            "description": "Build tool (uses Ghidra's buildExtension.gradle)",
            "scope": "excluded",
            "purl": "pkg:generic/gradle",
        }
    )
    components.append(
        {
            "type": "platform",
            "name": "OpenJDK",
            "version": "21",
            "description": "Java Development Kit (required for compilation and runtime)",
            "scope": "required",
            "purl": "pkg:generic/openjdk@21",
        }
    )

    # ─── Test dependencies ───
    components.append(
        {
            "type": "library",
            "name": "pytest",
            "version": "8.0+",
            "description": "Python test framework (test-time only)",
            "scope": "excluded",
            "purl": "pkg:pypi/pytest",
        }
    )

    # ─── CI/CD tools ───
    ci_tools = [
        ("pre-commit", "Pre-commit hook framework"),
        ("black", "Python code formatter"),
        ("flake8", "Python linter"),
        ("isort", "Python import sorter"),
        ("bandit", "Python security linter"),
    ]
    for name, desc in ci_tools:
        components.append(
            {
                "type": "application",
                "name": name,
                "description": f"{desc} (CI/CD only, not shipped)",
                "scope": "excluded",
                "purl": f"pkg:pypi/{name}",
            }
        )

    # ─── Build the full SBOM ───
    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": [
                {
                    "vendor": "ghidra-cuda",
                    "name": "generate_sbom.py",
                    "version": "1.0",
                }
            ],
            "authors": [{"name": "Christopher Wright"}],
            "component": {
                "type": "application",
                "name": "ghidra-cuda",
                "version": version,
                "description": "Ghidra processor module for NVIDIA SASS (GPU) binary disassembly and decompilation",
                "licenses": [{"license": {"id": LICENSE_ID}}],
                "supplier": {"name": "Christopher Wright"},
                "purl": f"{PURL_BASE}@{version}",
            },
        },
        "components": components,
    }

    return sbom


def main():
    parser = argparse.ArgumentParser(
        description="Generate CycloneDX SBOM for ghidra-cuda"
    )
    parser.add_argument("-o", "--output", help="Output file (default: stdout)")
    parser.add_argument(
        "--version",
        help="Version string (default: derived from the repository's git tags)",
    )
    args = parser.parse_args()

    sbom = build_sbom(args.version or repo_version())
    output = json.dumps(sbom, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
            f.write("\n")
        print(f"SBOM written to {args.output} ({len(sbom['components'])} components)")
    else:
        print(output)


if __name__ == "__main__":
    main()
