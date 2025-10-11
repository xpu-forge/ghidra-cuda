#!/usr/bin/env python3
"""
Parse cuobjdump -sass output to build an instruction encoding database.
Maps: (lo64, hi64) -> (mnemonic, operands, modifiers)

Usage:
    cuobjdump -sass test.cubin > test.sass
    python analyze_encodings.py test.sass
"""

import re
import sys
from collections import defaultdict


def parse_cuobjdump_sass(sass_path):
    """Parse cuobjdump -sass output to extract instruction encodings."""
    encodings = []

    with open(sass_path, "r") as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # Match instruction line: /*offset*/ MNEMONIC operands ; /* hex */
        m = re.match(r"/\*([0-9a-f]+)\*/\s+(.+?)\s*;\s*/\*\s*(0x[0-9a-f]+)\s*\*/", line)
        if m:
            offset = int(m.group(1), 16)
            text = m.group(2).strip()
            lo64 = int(m.group(3), 16)

            # Next line has hi64
            hi64 = 0
            if i + 1 < len(lines):
                m2 = re.match(r"\s*/\*\s*(0x[0-9a-f]+)\s*\*/", lines[i + 1].strip())
                if m2:
                    hi64 = int(m2.group(1), 16)
                    i += 1

            # Extract opcode bits [11:0]
            opcode = lo64 & 0xFFF

            # Split mnemonic from operands
            parts = text.split(None, 1)
            mnemonic = parts[0] if parts else text
            operands = parts[1] if len(parts) > 1 else ""

            encodings.append(
                {
                    "offset": offset,
                    "mnemonic": mnemonic,
                    "operands": operands,
                    "lo64": lo64,
                    "hi64": hi64,
                    "opcode": opcode,
                }
            )

        i += 1

    return encodings


def analyze_opcode_bits(encodings):
    """Analyze bit patterns to identify opcode and operand field positions."""
    by_mnemonic = defaultdict(list)
    for enc in encodings:
        # Group by base mnemonic (strip modifiers like .EQ, .E, .SYNC)
        base = enc["mnemonic"].split(".")[0]
        by_mnemonic[base].append(enc)

    print(
        f"Found {len(by_mnemonic)} unique base mnemonics "
        f"across {len(encodings)} instructions\n"
    )

    for mnemonic, instances in sorted(by_mnemonic.items(), key=lambda x: -len(x[1])):
        print(f"{mnemonic}: {len(instances)} instances")

        # Find constant bits across all instances (= opcode bits)
        all_lo = [inst["lo64"] for inst in instances]
        constant_mask = 0xFFFFFFFFFFFFFFFF
        for lo in all_lo[1:]:
            constant_mask &= ~(all_lo[0] ^ lo)

        opcode_12 = all_lo[0] & 0xFFF
        print(f"  opcode[11:0] = 0x{opcode_12:03X}")
        print(f"  constant mask = 0x{constant_mask:016X}")

        # Show variable bits (= operand fields)
        variable_mask = ~constant_mask & 0xFFFFFFFFFFFFFFFF
        if variable_mask:
            print(f"  variable mask = 0x{variable_mask:016X}")

        # Show a few examples
        for inst in instances[:3]:
            print(f"    {inst['mnemonic']:12s} {inst['operands']}")
            print(f"      lo64=0x{inst['lo64']:016X}  hi64=0x{inst['hi64']:016X}")

        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python analyze_encodings.py <cuobjdump_sass_output>")
        sys.exit(1)

    encodings = parse_cuobjdump_sass(sys.argv[1])
    print(f"Parsed {len(encodings)} instructions\n")
    analyze_opcode_bits(encodings)
