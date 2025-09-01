#!/usr/bin/env python3
"""
Generate test CUDA programs and compile to cubin for testing the Ghidra module.

If nvcc is available, compiles actual CUDA programs.
If not, creates synthetic cubin-like ELF files with known instruction bytes
for testing the loader and disassembler.
"""

import struct
import os
import subprocess
import sys

# Simple CUDA test programs
TEST_PROGRAMS = {
    "simple_add": """
__global__ void simple_add(float* a, float* b, float* c, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) {
        c[i] = a[i] + b[i];
    }
}
""",
    "shared_mem": """
__global__ void shared_reduce(float* input, float* output, int n) {
    __shared__ float sdata[256];
    int tid = threadIdx.x;
    int i = blockIdx.x * blockDim.x + threadIdx.x;

    sdata[tid] = (i < n) ? input[i] : 0.0f;
    __syncthreads();

    for (int s = blockDim.x / 2; s > 0; s >>= 1) {
        if (tid < s) {
            sdata[tid] += sdata[tid + s];
        }
        __syncthreads();
    }

    if (tid == 0) output[blockIdx.x] = sdata[0];
}
""",
    "matmul": """
__global__ void matmul(float* A, float* B, float* C, int N) {
    int row = blockIdx.y * blockDim.y + threadIdx.y;
    int col = blockIdx.x * blockDim.x + threadIdx.x;

    if (row < N && col < N) {
        float sum = 0.0f;
        for (int k = 0; k < N; k++) {
            sum += A[row * N + k] * B[k * N + col];
        }
        C[row * N + col] = sum;
    }
}
""",
}


def compile_cuda(name, source, output_dir, sm="sm_80"):
    """Compile a CUDA source to cubin."""
    src_path = os.path.join(output_dir, f"{name}.cu")
    cubin_path = os.path.join(output_dir, f"{name}.cubin")
    sass_path = os.path.join(output_dir, f"{name}.sass")

    with open(src_path, 'w') as f:
        f.write(source)

    # Compile to cubin
    try:
        subprocess.run(
            ["nvcc", "--cubin", f"--gpu-architecture={sm}", src_path, "-o", cubin_path],
            check=True, capture_output=True, text=True
        )
        print(f"  Compiled {name}.cubin")
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        print(f"  WARNING: Could not compile {name}: {e}")
        return False

    # Disassemble to SASS text (paired hex + mnemonic for encoding analysis)
    try:
        result = subprocess.run(
            ["cuobjdump", "-sass", cubin_path],
            capture_output=True, text=True
        )
        with open(sass_path, 'w') as f:
            f.write(result.stdout)
        print(f"  Disassembled to {name}.sass")
    except (FileNotFoundError, subprocess.CalledProcessError):
        # Fall back to nvdisasm if cuobjdump not available
        try:
            result = subprocess.run(
                ["nvdisasm", cubin_path],
                capture_output=True, text=True
            )
            with open(sass_path, 'w') as f:
                f.write(result.stdout)
            print(f"  Disassembled to {name}.sass (via nvdisasm)")
        except (FileNotFoundError, subprocess.CalledProcessError):
            pass

    return True


def create_synthetic_cubin(output_dir):
    """
    Create a minimal synthetic cubin ELF with known SASS instruction bytes.
    Used when nvcc is not available.
    """
    cubin_path = os.path.join(output_dir, "synthetic_test.cubin")

    # Known sm_80 instruction encodings (from nvdisasm/CuAssembler):
    # Each instruction is 16 bytes (128 bits): lo64 | hi64
    instructions = [
        # S2R R0, SR_TID.X     — read threadIdx.x
        (0x0000000000007919, 0x000e220000002100),
        # S2R R3, SR_CTAID.X   — read blockIdx.x
        (0x0000000000037919, 0x000e220000002500),
        # IMAD R0, R3, c[0x0][0x28], R0  — R0 = R3 * blockDim + R0
        (0x00000a0003007a24, 0x000fc800078e0200),
        # ISETP.GE.AND P0, PT, R0, R5, PT  — compare R0 >= R5
        (0x000000050000720c, 0x000fda0003f06270),
        # EXIT                  — terminate thread
        (0x000000000000794d, 0x000fea0003800000),
        # NOP                   — padding
        (0x0000000000007918, 0x000fc00000000000),
    ]

    # Build instruction bytes
    code = b''
    for lo, hi in instructions:
        code += struct.pack('<QQ', lo, hi)

    # Build a minimal 64-bit ELF with EM_CUDA
    # String table
    strtab = b'\x00.text.test_kernel\x00.shstrtab\x00'

    # Compute offsets
    elf_hdr_size = 64
    code_offset = elf_hdr_size
    strtab_offset = code_offset + len(code)
    # Align section headers to 8 bytes
    sh_offset = strtab_offset + len(strtab)
    padding = b''
    while sh_offset % 8 != 0:
        padding += b'\x00'
        sh_offset += 1

    # ELF64 Header (64 bytes)
    elf_header = bytearray(64)
    elf_header[0:4] = b'\x7fELF'
    elf_header[4] = 2       # ELFCLASS64
    elf_header[5] = 1       # ELFDATA2LSB (little-endian)
    elf_header[6] = 1       # EV_CURRENT
    elf_header[7] = 0x33    # ELFOSABI_CUDA
    struct.pack_into('<H', elf_header, 16, 2)      # e_type = ET_EXEC
    struct.pack_into('<H', elf_header, 18, 190)     # e_machine = EM_CUDA
    struct.pack_into('<I', elf_header, 20, 1)       # e_version
    struct.pack_into('<Q', elf_header, 24, 0)       # e_entry
    struct.pack_into('<Q', elf_header, 32, 0)       # e_phoff (no program headers)
    struct.pack_into('<Q', elf_header, 40, sh_offset) # e_shoff
    struct.pack_into('<I', elf_header, 48, 0x50)    # e_flags = EF_CUDA_SM80
    struct.pack_into('<H', elf_header, 52, 64)      # e_ehsize
    struct.pack_into('<H', elf_header, 58, 64)      # e_shentsize
    struct.pack_into('<H', elf_header, 60, 3)       # e_shnum (null + .text + .shstrtab)
    struct.pack_into('<H', elf_header, 62, 2)       # e_shstrndx

    # Section headers (3 entries, 64 bytes each)
    # [0] NULL section
    sh_null = bytearray(64)

    # [1] .text.test_kernel
    sh_text = bytearray(64)
    struct.pack_into('<I', sh_text, 0, 1)              # sh_name offset
    struct.pack_into('<I', sh_text, 4, 1)              # sh_type = SHT_PROGBITS
    struct.pack_into('<Q', sh_text, 8, 0x6)            # sh_flags = ALLOC | EXECINSTR
    struct.pack_into('<Q', sh_text, 16, 0)             # sh_addr
    struct.pack_into('<Q', sh_text, 24, code_offset)   # sh_offset
    struct.pack_into('<Q', sh_text, 32, len(code))     # sh_size
    struct.pack_into('<Q', sh_text, 56, 16)            # sh_addralign

    # [2] .shstrtab
    sh_shstrtab = bytearray(64)
    name_offset = strtab.index(b'.shstrtab')
    struct.pack_into('<I', sh_shstrtab, 0, name_offset) # sh_name
    struct.pack_into('<I', sh_shstrtab, 4, 3)            # sh_type = SHT_STRTAB
    struct.pack_into('<Q', sh_shstrtab, 24, strtab_offset) # sh_offset
    struct.pack_into('<Q', sh_shstrtab, 32, len(strtab))   # sh_size

    # Write the ELF
    with open(cubin_path, 'wb') as f:
        f.write(bytes(elf_header))
        f.write(code)
        f.write(strtab)
        f.write(padding)
        f.write(bytes(sh_null))
        f.write(bytes(sh_text))
        f.write(bytes(sh_shstrtab))

    print(f"  Created synthetic cubin: {cubin_path} ({os.path.getsize(cubin_path)} bytes)")
    return True


def main():
    output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "test", "cubins")
    os.makedirs(output_dir, exist_ok=True)

    print("=== Generating test corpus ===")
    print(f"Output directory: {output_dir}")
    print()

    has_nvcc = False
    try:
        subprocess.run(["nvcc", "--version"], capture_output=True, check=True)
        has_nvcc = True
        print("nvcc found — compiling real CUDA programs")
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("nvcc not found — creating synthetic test cubins only")

    if has_nvcc:
        for name, source in TEST_PROGRAMS.items():
            print(f"\nCompiling: {name}")
            compile_cuda(name, source, output_dir)

    print(f"\nCreating synthetic test cubin:")
    create_synthetic_cubin(output_dir)

    print("\n=== Corpus generation complete ===")


if __name__ == "__main__":
    main()
