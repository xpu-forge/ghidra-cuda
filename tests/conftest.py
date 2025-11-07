"""Shared pytest fixtures for ghidra-cuda tests."""

import os
import shutil
import tempfile

import pytest

# Project root is one level up from the tests/ directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def saxpy_cubin():
    """Path to the saxpy_sm80.cubin test file."""
    path = os.path.join(PROJECT_ROOT, "test", "cubins", "saxpy_sm80.cubin")
    assert os.path.isfile(path), f"Test cubin not found: {path}"
    return path


@pytest.fixture
def saxpy_fatbin():
    """Path to the saxpy_multi.fatbin test file."""
    path = os.path.join(PROJECT_ROOT, "test", "cubins", "saxpy_multi.fatbin")
    assert os.path.isfile(path), f"Test fatbin not found: {path}"
    return path


@pytest.fixture
def tmp_cubin(saxpy_cubin):
    """Temporary copy of saxpy_sm80.cubin for tests that modify files."""
    tmpdir = tempfile.mkdtemp()
    dst = os.path.join(tmpdir, "saxpy_sm80.cubin")
    shutil.copy2(saxpy_cubin, dst)
    yield dst
    shutil.rmtree(tmpdir, ignore_errors=True)
