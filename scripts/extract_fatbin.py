#!/usr/bin/env python3
"""
Extract cubins from NVIDIA CUDA fatbin files.

Usage:
    python3 extract_fatbin.py input.fatbin [--sm SM_VERSION] [-o OUTPUT]
    python3 extract_fatbin.py input.fatbin --list
    python3 extract_fatbin.py host_binary [--host] [--list]

If --sm is not specified, extracts the highest SM version cubin found.

Input auto-detection (without --host):
  - Starts with fatbin magic (0xBA55ED50) -> standalone fatbin
  - Starts with ELF magic and machine type != 190 -> host binary with embedded fatbins
  - Starts with ELF magic and machine type == 190 -> CUDA cubin (import directly into Ghidra)
"""

import argparse
import os
import struct
import sys

FATBIN_MAGIC = 0xBA55ED50
FATBIN_MAGIC_BYTES = b"\x50\xed\x55\xba"
ELF_MAGIC = b"\x7fELF"
EM_CUDA = 190  # ELF machine type for CUDA cubins

KIND_PTX = 1
KIND_ELF = 2


# ---------------------------------------------------------------------------
# Fatbin parsing
# ---------------------------------------------------------------------------


def parse_fatbin(data, base_offset=0):
    """Parse fatbin header and return list of entries.

    base_offset is added to data_offset values so callers working on a
    sub-slice can still report file-absolute offsets.
    """
    if len(data) < 16:
        return []

    magic = struct.unpack_from("<I", data, 0)[0]
    if magic != FATBIN_MAGIC:
        print(f"Error: not a fatbin (magic=0x{magic:08X})", file=sys.stderr)
        return []

    struct.unpack_from("<H", data, 4)  # version (unused)
    header_size = struct.unpack_from("<H", data, 6)[0]
    struct.unpack_from("<Q", data, 8)  # fat_size (unused)

    entries = []
    pos = header_size

    while pos + 24 < len(data):
        kind = struct.unpack_from("<H", data, pos)[0]
        entry_header_size = struct.unpack_from("<I", data, pos + 4)[0]
        payload_size = struct.unpack_from("<Q", data, pos + 8)[0]

        if entry_header_size < 24 or entry_header_size > 4096:
            break
        if payload_size <= 0 or pos + entry_header_size + payload_size > len(data):
            break

        sm_version = struct.unpack_from("<I", data, pos + 28)[0]
        data_offset = pos + entry_header_size

        kind_name = {KIND_PTX: "PTX", KIND_ELF: "ELF"}.get(kind, f"UNK({kind})")

        entries.append(
            {
                "kind": kind,
                "kind_name": kind_name,
                "sm_version": sm_version,
                "data_offset": data_offset + base_offset,
                "data_size": payload_size,
            }
        )

        pos += entry_header_size + payload_size
        pos = (pos + 7) & ~7  # Align to 8

    return entries


# ---------------------------------------------------------------------------
# Host ELF helpers
# ---------------------------------------------------------------------------


def elf_machine_type(data):
    """Return the e_machine field from an ELF header, or -1 if not ELF."""
    if len(data) < 20 or data[:4] != ELF_MAGIC:
        return -1
    return struct.unpack_from("<H", data, 18)[0]


def find_fatbins_in_elf(data):
    """Scan *data* for all occurrences of the fatbin magic byte sequence.

    Returns a list of byte offsets where the magic 0xBA55ED50 (little-endian
    bytes: 0x50 0xed 0x55 0xba) is found.  Each offset is the start of a
    potential embedded fatbin structure.
    """
    offsets = []
    start = 0
    while True:
        idx = data.find(FATBIN_MAGIC_BYTES, start)
        if idx == -1:
            break
        offsets.append(idx)
        start = idx + 1
    return offsets


# ---------------------------------------------------------------------------
# Shared formatting helpers
# ---------------------------------------------------------------------------


def _print_entries(label, entries, data):
    """Print a human-readable listing of fatbin *entries*."""
    print(f"  {label}: {len(entries)} entries")
    for i, e in enumerate(entries):
        is_elf = ""
        if e["kind"] == KIND_ELF and e["data_size"] > 4:
            # data_offset is file-absolute; slice from the full data bytes
            slice_start = e["data_offset"]
            elf_magic = data[slice_start : slice_start + 4]
            if elf_magic == ELF_MAGIC:
                is_elf = " [valid ELF]"
        print(
            f"    [{i}] {e['kind_name']} sm_{e['sm_version']} "
            f"offset=0x{e['data_offset']:x} size={e['data_size']}{is_elf}"
        )


# ---------------------------------------------------------------------------
# Main logic
# ---------------------------------------------------------------------------


def process_standalone_fatbin(data, args):
    """Handle a file that is itself a fatbin."""
    entries = parse_fatbin(data)
    if not entries:
        print("No entries found in fatbin", file=sys.stderr)
        sys.exit(1)

    if args.list:
        print(f"Fatbin: {args.input} ({len(data)} bytes, {len(entries)} entries)")
        _print_entries("entries", entries, data)
        sys.exit(0)

    _extract_cubin(data, entries, args)


def process_host_elf(data, args):
    """Handle a host ELF binary that may contain embedded fatbins."""
    offsets = find_fatbins_in_elf(data)
    if not offsets:
        print("No embedded fatbins found in host ELF", file=sys.stderr)
        sys.exit(1)

    if args.list:
        print(f"Host ELF: {args.input} ({len(data)} bytes)")
        print(f"Found {len(offsets)} embedded fatbin(s):")
        for fb_idx, off in enumerate(offsets):
            slice_data = data[off:]
            entries = parse_fatbin(slice_data, base_offset=off)
            print(
                f"\n  Fatbin #{fb_idx} at file offset 0x{off:x} — {len(entries)} entries"
            )
            _print_entries(f"fatbin #{fb_idx}", entries, data)
        sys.exit(0)

    # Extraction: collect all ELF entries across all embedded fatbins
    all_elf_entries = []
    for off in offsets:
        slice_data = data[off:]
        entries = parse_fatbin(slice_data, base_offset=off)
        all_elf_entries.extend(e for e in entries if e["kind"] == KIND_ELF)

    if not all_elf_entries:
        print("No ELF/cubin entries found in any embedded fatbin", file=sys.stderr)
        sys.exit(1)

    _extract_cubin(data, all_elf_entries, args)


def _extract_cubin(data, entries, args):
    """Select and write a cubin from *entries*, respecting --sm."""
    elf_entries = [e for e in entries if e["kind"] == KIND_ELF]
    if not elf_entries:
        print("No ELF/cubin entries found in fatbin", file=sys.stderr)
        sys.exit(1)

    if args.sm:
        target = [e for e in elf_entries if e["sm_version"] == args.sm]
        if not target:
            available = [str(e["sm_version"]) for e in elf_entries]
            print(
                f"SM {args.sm} not found. Available: {', '.join(available)}",
                file=sys.stderr,
            )
            sys.exit(1)
        entry = target[0]
    else:
        entry = max(elf_entries, key=lambda e: e["sm_version"])

    off = entry["data_offset"]
    cubin_data = data[off : off + entry["data_size"]]

    # Verify it's a valid ELF
    if cubin_data[:4] != ELF_MAGIC:
        print("Error: extracted data is not a valid ELF", file=sys.stderr)
        sys.exit(1)

    output = (
        args.output
        or os.path.splitext(args.input)[0] + f"_sm{entry['sm_version']}.cubin"
    )
    with open(output, "wb") as f:
        f.write(cubin_data)

    print(
        f"Extracted sm_{entry['sm_version']} cubin: {output} ({len(cubin_data)} bytes)"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Extract cubins from CUDA fatbin files or host ELF binaries",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("input", help="Input file (fatbin, host ELF, or cubin)")
    parser.add_argument(
        "--sm", type=int, help="SM version to extract (e.g., 80, 86, 90)"
    )
    parser.add_argument(
        "--list", action="store_true", help="List entries without extracting"
    )
    parser.add_argument("-o", "--output", help="Output cubin file")
    parser.add_argument(
        "--host",
        action="store_true",
        help="Treat input as a host ELF binary with embedded fatbins",
    )
    args = parser.parse_args()

    with open(args.input, "rb") as f:
        data = f.read()

    if args.host:
        # Explicit override: always treat as host binary
        process_host_elf(data, args)
        return

    # Auto-detect based on file header
    if data[:4] == FATBIN_MAGIC_BYTES:
        # Standalone fatbin
        process_standalone_fatbin(data, args)

    elif data[:4] == ELF_MAGIC:
        machine = elf_machine_type(data)
        if machine == EM_CUDA:
            # This is already a cubin — nothing to extract
            print(
                f"Error: '{args.input}' is a CUDA cubin (ELF machine type {EM_CUDA}). "
                "Import it directly into Ghidra with CubinLoader.",
                file=sys.stderr,
            )
            sys.exit(1)
        else:
            # Host ELF — scan for embedded fatbins
            process_host_elf(data, args)

    else:
        magic_hex = " ".join(f"{b:02x}" for b in data[:4])
        print(
            f"Error: '{args.input}' is not a fatbin or ELF file "
            f"(first 4 bytes: {magic_hex})",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
