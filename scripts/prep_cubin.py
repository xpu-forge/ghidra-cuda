#!/usr/bin/env python3
"""
Preprocess CUDA cubin files for Ghidra import.

Cubins have multiple LOAD segments at VirtAddr 0, which causes Ghidra's ELF
loader to crash. This script zeroes the program header table pointer, forcing
Ghidra to use section-based loading instead. Section headers are preserved
and contain all the information needed for correct disassembly.

Usage:
    python3 prep_cubin.py input.cubin [output.cubin]
    python3 prep_cubin.py *.cubin              # patch in-place
"""

import struct
import sys
import os


def patch_cubin(path, output=None):
    with open(path, 'rb') as f:
        data = bytearray(f.read())

    # Verify ELF magic
    if data[:4] != b'\x7fELF':
        print(f"  Skipping {path}: not an ELF file")
        return False

    # Check if it's a CUDA ELF (machine type at offset 18)
    machine = struct.unpack_from('<H', data, 18)[0]
    if machine != 190:  # EM_CUDA
        print(f"  Skipping {path}: not a CUDA binary (machine={machine})")
        return False

    # Check ELF class
    elf_class = data[4]
    if elf_class == 2:  # 64-bit
        phoff = struct.unpack_from('<Q', data, 32)[0]
        phnum = struct.unpack_from('<H', data, 56)[0]
        if phoff == 0 and phnum == 0:
            print(f"  {path}: already patched")
            return True
        struct.pack_into('<Q', data, 32, 0)   # e_phoff = 0
        struct.pack_into('<H', data, 56, 0)   # e_phnum = 0
    elif elf_class == 1:  # 32-bit
        phoff = struct.unpack_from('<I', data, 28)[0]
        phnum = struct.unpack_from('<H', data, 44)[0]
        if phoff == 0 and phnum == 0:
            print(f"  {path}: already patched")
            return True
        struct.pack_into('<I', data, 28, 0)   # e_phoff = 0
        struct.pack_into('<H', data, 44, 0)   # e_phnum = 0

    out = output or path
    with open(out, 'wb') as f:
        f.write(data)

    print(f"  Patched {out}: disabled program headers ({phnum} segments removed)")
    return True


def main():
    if len(sys.argv) < 2:
        print("Usage: prep_cubin.py <cubin> [output]")
        print("       prep_cubin.py *.cubin  (patch in-place)")
        sys.exit(1)

    files = sys.argv[1:]
    output = None

    # If exactly 2 args and second doesn't look like a cubin, treat as output
    if len(files) == 2 and not files[1].endswith('.cubin'):
        output = files[1]
        files = [files[0]]

    for path in files:
        if not os.path.exists(path):
            print(f"  File not found: {path}")
            continue
        patch_cubin(path, output)


if __name__ == "__main__":
    main()
