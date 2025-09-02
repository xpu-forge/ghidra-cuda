#!/bin/bash
# Compile all .cu files to cubins and disassemble them
# Runs inside the CUDA Docker container

set -e
cd /workspace

for cu in *.cu; do
    name="${cu%.cu}"
    echo "=== Compiling $name ==="

    # Compile to cubin for sm_80
    nvcc --cubin --gpu-architecture=sm_80 "$cu" -o "${name}_sm80.cubin"
    echo "  Created ${name}_sm80.cubin ($(stat -c%s ${name}_sm80.cubin) bytes)"

    # Disassemble with cuobjdump -sass (hex + mnemonic pairs)
    cuobjdump -sass "${name}_sm80.cubin" > "${name}_sm80.sass" 2>&1
    echo "  Disassembled to ${name}_sm80.sass ($(wc -l < ${name}_sm80.sass) lines)"

    # Also get raw nvdisasm output
    nvdisasm "${name}_sm80.cubin" > "${name}_sm80.nvdisasm" 2>&1
    echo "  nvdisasm to ${name}_sm80.nvdisasm"

    echo ""
done

echo "=== All done ==="
ls -la *.cubin *.sass *.nvdisasm 2>/dev/null
