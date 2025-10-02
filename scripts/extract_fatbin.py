#!/usr/bin/env python3
"""
Extract cubins from NVIDIA CUDA fatbin files.

Usage:
    python3 extract_fatbin.py input.fatbin [--sm SM_VERSION] [-o OUTPUT]
    python3 extract_fatbin.py input.fatbin --list

If --sm is not specified, extracts the highest SM version cubin found.
"""

import struct
import sys
import os
import argparse

FATBIN_MAGIC = 0xBA55ED50
KIND_PTX = 1
KIND_ELF = 2


def parse_fatbin(data):
    """Parse fatbin header and return list of entries."""
    if len(data) < 16:
        return []

    magic = struct.unpack_from('<I', data, 0)[0]
    if magic != FATBIN_MAGIC:
        print(f"Error: not a fatbin (magic=0x{magic:08X})", file=sys.stderr)
        return []

    version = struct.unpack_from('<H', data, 4)[0]
    header_size = struct.unpack_from('<H', data, 6)[0]
    fat_size = struct.unpack_from('<Q', data, 8)[0]

    entries = []
    pos = header_size

    while pos + 24 < len(data):
        kind = struct.unpack_from('<H', data, pos)[0]
        entry_header_size = struct.unpack_from('<I', data, pos + 4)[0]
        payload_size = struct.unpack_from('<Q', data, pos + 8)[0]

        if entry_header_size < 24 or entry_header_size > 4096:
            break
        if payload_size <= 0 or pos + entry_header_size + payload_size > len(data):
            break

        sm_version = struct.unpack_from('<I', data, pos + 28)[0]
        data_offset = pos + entry_header_size

        kind_name = {KIND_PTX: 'PTX', KIND_ELF: 'ELF'}.get(kind, f'UNK({kind})')

        entries.append({
            'kind': kind,
            'kind_name': kind_name,
            'sm_version': sm_version,
            'data_offset': data_offset,
            'data_size': payload_size,
        })

        pos += entry_header_size + payload_size
        pos = (pos + 7) & ~7  # Align to 8

    return entries


def main():
    parser = argparse.ArgumentParser(description='Extract cubins from CUDA fatbin files')
    parser.add_argument('input', help='Input fatbin file')
    parser.add_argument('--sm', type=int, help='SM version to extract (e.g., 80, 86, 90)')
    parser.add_argument('--list', action='store_true', help='List entries without extracting')
    parser.add_argument('-o', '--output', help='Output cubin file')
    args = parser.parse_args()

    with open(args.input, 'rb') as f:
        data = f.read()

    entries = parse_fatbin(data)
    if not entries:
        print("No entries found in fatbin", file=sys.stderr)
        sys.exit(1)

    if args.list:
        print(f"Fatbin: {args.input} ({len(data)} bytes, {len(entries)} entries)")
        for i, e in enumerate(entries):
            is_elf = ""
            if e['kind'] == KIND_ELF and e['data_size'] > 4:
                elf_magic = data[e['data_offset']:e['data_offset']+4]
                if elf_magic == b'\x7fELF':
                    is_elf = " [valid ELF]"
            print(f"  [{i}] {e['kind_name']} sm_{e['sm_version']} "
                  f"offset=0x{e['data_offset']:x} size={e['data_size']}{is_elf}")
        sys.exit(0)

    # Find the best cubin entry
    elf_entries = [e for e in entries if e['kind'] == KIND_ELF]
    if not elf_entries:
        print("No ELF/cubin entries found in fatbin", file=sys.stderr)
        sys.exit(1)

    if args.sm:
        target = [e for e in elf_entries if e['sm_version'] == args.sm]
        if not target:
            available = [str(e['sm_version']) for e in elf_entries]
            print(f"SM {args.sm} not found. Available: {', '.join(available)}", file=sys.stderr)
            sys.exit(1)
        entry = target[0]
    else:
        entry = max(elf_entries, key=lambda e: e['sm_version'])

    cubin_data = data[entry['data_offset']:entry['data_offset'] + entry['data_size']]

    # Verify it's a valid ELF
    if cubin_data[:4] != b'\x7fELF':
        print("Error: extracted data is not a valid ELF", file=sys.stderr)
        sys.exit(1)

    output = args.output or os.path.splitext(args.input)[0] + f"_sm{entry['sm_version']}.cubin"
    with open(output, 'wb') as f:
        f.write(cubin_data)

    print(f"Extracted sm_{entry['sm_version']} cubin: {output} ({len(cubin_data)} bytes)")


if __name__ == "__main__":
    main()
