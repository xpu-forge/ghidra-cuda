"""Tests for scripts/prep_cubin.py."""

import os
import struct
import subprocess
import sys
import tempfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(PROJECT_ROOT, "scripts", "prep_cubin.py")


class TestPatchCubin:
    """Tests for prep_cubin.py patching behavior."""

    def test_patch_cubin(self, tmp_cubin):
        """Patching a real cubin should zero e_phoff and e_phnum."""
        # Verify the original has non-zero program headers
        with open(tmp_cubin, "rb") as f:
            data = f.read()
        elf_class = data[4]
        if elf_class == 2:  # 64-bit
            assert (
                struct.unpack_from("<Q", data, 32)[0] != 0
            ), "e_phoff should be non-zero"
            assert (
                struct.unpack_from("<H", data, 56)[0] != 0
            ), "e_phnum should be non-zero"
        else:  # 32-bit
            assert (
                struct.unpack_from("<I", data, 28)[0] != 0
            ), "e_phoff should be non-zero"
            assert (
                struct.unpack_from("<H", data, 44)[0] != 0
            ), "e_phnum should be non-zero"

        # Run the patcher
        result = subprocess.run(
            [sys.executable, SCRIPT, tmp_cubin],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0

        # Verify patched values
        with open(tmp_cubin, "rb") as f:
            patched = f.read()
        if elf_class == 2:
            phoff = struct.unpack_from("<Q", patched, 32)[0]
            phnum = struct.unpack_from("<H", patched, 56)[0]
        else:
            phoff = struct.unpack_from("<I", patched, 28)[0]
            phnum = struct.unpack_from("<H", patched, 44)[0]

        assert phoff == 0, "e_phoff should be zeroed"
        assert phnum == 0, "e_phnum should be zeroed"

    def test_already_patched(self, tmp_cubin):
        """Patching twice should report 'already patched'."""
        # First patch
        subprocess.run(
            [sys.executable, SCRIPT, tmp_cubin],
            capture_output=True,
            text=True,
        )
        # Second patch
        result = subprocess.run(
            [sys.executable, SCRIPT, tmp_cubin],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "already patched" in result.stdout

    def test_not_elf(self):
        """Running on a non-ELF file should skip it."""
        with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tmp:
            tmp.write(b"This is not an ELF file at all\n")
            tmp_path = tmp.name

        try:
            result = subprocess.run(
                [sys.executable, SCRIPT, tmp_path],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            assert "not an ELF" in result.stdout
        finally:
            os.unlink(tmp_path)

    def test_not_cuda(self):
        """A minimal ELF with wrong machine type should be skipped."""
        # Build a minimal 64-bit ELF header with machine type 0x3E (x86-64)
        elf_header = bytearray(64)
        # ELF magic
        elf_header[0:4] = b"\x7fELF"
        # ELF class: 64-bit
        elf_header[4] = 2
        # Data encoding: little-endian
        elf_header[5] = 1
        # ELF version
        elf_header[6] = 1
        # e_machine = 0x3E (x86-64), NOT 190 (CUDA)
        struct.pack_into("<H", elf_header, 18, 0x3E)

        with tempfile.NamedTemporaryFile(suffix=".cubin", delete=False) as tmp:
            tmp.write(bytes(elf_header))
            tmp_path = tmp.name

        try:
            result = subprocess.run(
                [sys.executable, SCRIPT, tmp_path],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            assert "not a CUDA binary" in result.stdout
        finally:
            os.unlink(tmp_path)
