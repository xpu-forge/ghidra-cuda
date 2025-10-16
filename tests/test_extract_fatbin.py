"""Tests for scripts/extract_fatbin.py."""

import os
import subprocess
import sys
import tempfile

# Project root is one level up from the tests/ directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(PROJECT_ROOT, "scripts", "extract_fatbin.py")

# Import parse_fatbin directly for unit tests
sys.path.insert(0, os.path.join(PROJECT_ROOT, "scripts"))
from extract_fatbin import parse_fatbin  # noqa: E402


class TestParseFatbin:
    """Unit tests for the parse_fatbin function."""

    def test_parse_fatbin_valid(self, saxpy_fatbin):
        """Parse saxpy_multi.fatbin and verify 3 entries with correct SM versions."""
        with open(saxpy_fatbin, "rb") as f:
            data = f.read()

        entries = parse_fatbin(data)

        assert len(entries) == 3
        sm_versions = sorted(e["sm_version"] for e in entries)
        assert sm_versions == [80, 86, 90]

        # All entries should be ELF kind
        for e in entries:
            assert e["kind"] == 2  # KIND_ELF
            assert e["kind_name"] == "ELF"
            assert e["data_size"] > 0

    def test_parse_fatbin_invalid(self):
        """Passing random bytes should return an empty list."""
        data = os.urandom(256)
        entries = parse_fatbin(data)
        assert entries == []

    def test_parse_fatbin_too_short(self):
        """Data shorter than the header should return an empty list."""
        entries = parse_fatbin(b"\x00" * 8)
        assert entries == []


class TestCLI:
    """Tests for the extract_fatbin.py command-line interface."""

    def test_list_mode(self, saxpy_fatbin):
        """--list should print SM versions found in the fatbin."""
        result = subprocess.run(
            [sys.executable, SCRIPT, saxpy_fatbin, "--list"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output = result.stdout
        assert "sm_80" in output
        assert "sm_86" in output
        assert "sm_90" in output

    def test_extract_sm80(self, saxpy_fatbin):
        """Extract --sm 80 and verify the output is a valid ELF."""
        with tempfile.NamedTemporaryFile(suffix=".cubin", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            result = subprocess.run(
                [sys.executable, SCRIPT, saxpy_fatbin, "--sm", "80", "-o", tmp_path],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            assert os.path.isfile(tmp_path)

            with open(tmp_path, "rb") as f:
                magic = f.read(4)
            assert magic == b"\x7fELF", "Extracted file should be a valid ELF"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_extract_best(self, saxpy_fatbin):
        """Without --sm, the highest SM version (90) should be selected."""
        with tempfile.NamedTemporaryFile(suffix=".cubin", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            result = subprocess.run(
                [sys.executable, SCRIPT, saxpy_fatbin, "-o", tmp_path],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0
            # Output message should mention sm_90 (the highest)
            assert "sm_90" in result.stdout

            with open(tmp_path, "rb") as f:
                magic = f.read(4)
            assert magic == b"\x7fELF"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_cubin_detection(self, saxpy_cubin):
        """Running on a .cubin should print an error about it being a cubin."""
        result = subprocess.run(
            [sys.executable, SCRIPT, saxpy_cubin, "--list"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert "cubin" in result.stderr.lower()
