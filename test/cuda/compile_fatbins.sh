#!/bin/bash
# Build multi-architecture containers for the gpu-extract round trip
# (scripts/gpu_extract_decode.py). Run inside nvidia/cuda:13.5.0-devel:
#
#   docker run --rm -v "$(pwd)/test/cuda:/workspace" \
#       nvidia/cuda:13.5.0-devel-ubuntu22.04 bash /workspace/compile_fatbins.sh
#
# Writes test/cuda/fatbins/: one fatbin per kernel carrying every SASS target
# CUDA 13.5 offers (sm_107 included, which ghidra-cuda must refuse), plus a
# host object built with -arch=all-major.
set -e
cd /workspace
mkdir -p fatbins
GENCODE=""
for sm in 75 80 86 88 89 90a 100a 103 107 110 120 121; do
    GENCODE="$GENCODE -gencode arch=compute_${sm},code=sm_${sm}"
done
for k in atomic_histogram branch_heavy matmul warp_reduce; do
    nvcc -fatbin $GENCODE "$k.cu" -o "fatbins/$k.fatbin"
done
nvcc -c -arch=all-major branch_heavy.cu -o fatbins/branch_heavy_all_major.o
ls -la fatbins
