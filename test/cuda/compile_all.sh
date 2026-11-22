#!/bin/bash
# Compile every .cu file in this directory to cubins for every supported SM
# version, plus disassemble each with cuobjdump and nvdisasm.
#
# Run inside a CUDA Docker container that has nvcc + cuobjdump + nvdisasm.
# Two toolchains are needed: CUDA 12 dropped Pascal (sm_60/61/62) and
# CUDA 13 dropped Volta (sm_70/72), while Blackwell needs CUDA 12.8 or later:
#
#   nvidia/cuda:11.8.0-devel-ubuntu22.04   — covers sm_60..sm_86
#   nvidia/cuda:13.5.0-devel-ubuntu22.04   — covers sm_75..sm_120
#
# CUDA 13 renamed sm_101 to sm_110, so sm_101 cubins are not built here.
#
# Run pattern from the project root:
#   docker run --rm --platform linux/amd64 \
#       -v "$(pwd)/test/cuda:/workspace" \
#       nvidia/cuda:13.5.0-devel-ubuntu22.04 \
#       bash /workspace/compile_all.sh modern
#
#   docker run --rm --platform linux/amd64 \
#       -v "$(pwd)/test/cuda:/workspace" \
#       nvidia/cuda:11.8.0-devel-ubuntu22.04 \
#       bash /workspace/compile_all.sh pascal
#
# Or "all" to attempt every SM with whichever nvcc is available (will skip
# unsupported targets with a warning).

set -e
cd /workspace

# Pick the SM list based on the first argument
MODE="${1:-all}"
case "$MODE" in
    pascal)
        SMS="60 61 62"
        ;;
    volta_turing)
        SMS="70 72 75"
        ;;
    ampere)
        SMS="80 86 89"
        ;;
    hopper)
        SMS="90"
        ;;
    blackwell)
        SMS="100 103 120"
        ;;
    modern)
        SMS="75 80 86 89 90 100 103 120"
        ;;
    legacy)
        SMS="60 61 62 70 72 75"
        ;;
    all)
        SMS="60 61 62 70 72 75 80 86 89 90 100 103 120"
        ;;
    *)
        echo "Usage: $0 {pascal|volta_turing|ampere|hopper|blackwell|modern|legacy|all}"
        exit 1
        ;;
esac

echo "=== Compiling for SM versions: $SMS ==="
echo

for cu in *.cu; do
    name="${cu%.cu}"
    echo "=== $name ==="

    for sm in $SMS; do
        out="${name}_sm_${sm}.cubin"
        sass="${name}_sm_${sm}.sass"
        nvd="${name}_sm_${sm}.nvdisasm"

        # Compile — skip silently if this nvcc doesn't support the target
        if ! nvcc --cubin --gpu-architecture=sm_${sm} "$cu" -o "$out" 2>/dev/null; then
            echo "  sm_${sm}: SKIPPED (nvcc does not support this arch)"
            continue
        fi

        size=$(stat -c%s "$out" 2>/dev/null || stat -f%z "$out" 2>/dev/null)
        echo "  sm_${sm}: $out ($size bytes)"

        # Disassemble (best-effort — older nvdisasm may not handle newer arches)
        cuobjdump -sass "$out" > "$sass" 2>&1 || true
        nvdisasm "$out" > "$nvd" 2>&1 || true
    done
    echo
done

echo "=== Done ==="
ls -la *.cubin 2>/dev/null | tail -50 || true
