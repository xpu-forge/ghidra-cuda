#!/bin/bash
# CI test script for ghidra-cuda
# Compiles test cubins via Docker, builds the extension, and runs headless tests.
# Usage: ./scripts/ci_test.sh [GHIDRA_INSTALL_DIR]

set -e

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

pass() { echo -e "${GREEN}[PASS]${NC} $*"; }
fail() { echo -e "${RED}[FAIL]${NC} $*"; }
info() { echo -e "${YELLOW}[INFO]${NC} $*"; }

# ---------------------------------------------------------------------------
# 1. Prerequisites
# ---------------------------------------------------------------------------

info "Checking prerequisites..."

check_cmd() {
    local cmd="$1"
    local hint="${2:-}"
    if ! command -v "$cmd" &>/dev/null; then
        echo "Error: '$cmd' not found${hint:+ — $hint}" >&2
        exit 1
    fi
}

check_cmd java  "install JDK 21 (see DEVELOPMENT.md)"
check_cmd gradle "install Gradle"

DOCKER_AVAILABLE=false
if command -v docker &>/dev/null && docker info &>/dev/null 2>&1; then
    DOCKER_AVAILABLE=true
    info "Docker is available — test cubins will be (re)compiled."
else
    info "Docker not available — skipping cubin compilation, using pre-built cubins."
fi

# ---------------------------------------------------------------------------
# 2. GHIDRA_INSTALL_DIR
# ---------------------------------------------------------------------------

if [[ -n "$1" ]]; then
    export GHIDRA_INSTALL_DIR="$1"
fi

if [[ -z "$GHIDRA_INSTALL_DIR" ]]; then
    echo "Error: GHIDRA_INSTALL_DIR not set." >&2
    echo "Pass it as an argument or export it before running this script." >&2
    echo "  Usage: $0 /path/to/ghidra_12.x_PUBLIC" >&2
    exit 1
fi

if [[ ! -d "$GHIDRA_INSTALL_DIR" ]]; then
    echo "Error: GHIDRA_INSTALL_DIR does not exist: $GHIDRA_INSTALL_DIR" >&2
    exit 1
fi

HEADLESS="$GHIDRA_INSTALL_DIR/support/analyzeHeadless"
if [[ ! -x "$HEADLESS" ]]; then
    echo "Error: analyzeHeadless not found at $HEADLESS" >&2
    exit 1
fi

info "GHIDRA_INSTALL_DIR = $GHIDRA_INSTALL_DIR"

# ---------------------------------------------------------------------------
# 3. Build the extension
# ---------------------------------------------------------------------------

info "Building extension (gradle buildExtension)..."
cd "$PROJECT_DIR"
gradle buildExtension

# Locate the built ZIP
EXTENSION_ZIP=$(ls "$PROJECT_DIR/dist/"*.zip 2>/dev/null | sort | tail -1)
if [[ -z "$EXTENSION_ZIP" ]]; then
    echo "Error: no extension ZIP found in $PROJECT_DIR/dist/" >&2
    exit 1
fi
info "Built: $EXTENSION_ZIP"

# ---------------------------------------------------------------------------
# 4. Install the extension into Ghidra
# ---------------------------------------------------------------------------

EXTENSIONS_DIR="$GHIDRA_INSTALL_DIR/Ghidra/Extensions"
mkdir -p "$EXTENSIONS_DIR"

# Remove any previous installation of this extension to ensure a clean install
EXTENSION_NAME=$(basename "$EXTENSION_ZIP" .zip)
if [[ -d "$EXTENSIONS_DIR/$EXTENSION_NAME" ]]; then
    info "Removing previous installation: $EXTENSIONS_DIR/$EXTENSION_NAME"
    rm -rf "$EXTENSIONS_DIR/$EXTENSION_NAME"
fi

info "Installing extension to $EXTENSIONS_DIR..."
unzip -q -o "$EXTENSION_ZIP" -d "$EXTENSIONS_DIR"
pass "Extension installed."

# ---------------------------------------------------------------------------
# 5. Compile test cubins via Docker (if available)
# ---------------------------------------------------------------------------

CUBINS_DIR="$PROJECT_DIR/test/cubins"
CUDA_DIR="$PROJECT_DIR/test/cuda"

if $DOCKER_AVAILABLE; then
    info "Compiling test cubins via Docker..."
    docker run --rm --platform linux/amd64 \
        -v "$CUDA_DIR:/workspace" \
        nvidia/cuda:13.5.0-devel-ubuntu22.04 \
        bash /workspace/compile_all.sh
    # Copy newly-compiled cubins into test/cubins/
    if compgen -G "$CUDA_DIR/*_sm80.cubin" &>/dev/null; then
        cp "$CUDA_DIR"/*_sm80.cubin "$CUBINS_DIR/"
        info "Cubins copied to $CUBINS_DIR."
    fi
fi

# ---------------------------------------------------------------------------
# 6. Headless tests
# ---------------------------------------------------------------------------

GHIDRA_PROJECT_DIR=$(mktemp -d)
GHIDRA_PROJECT_NAME="ci_test_$$"
trap 'rm -rf "$GHIDRA_PROJECT_DIR"' EXIT

# Collect test cubins
TEST_CUBINS=()
while IFS= read -r f; do TEST_CUBINS+=("$f"); done < <(ls "$CUBINS_DIR"/*_sm80.cubin 2>/dev/null | sort)

if [[ ${#TEST_CUBINS[@]} -eq 0 ]]; then
    echo "Error: no *_sm80.cubin files found in $CUBINS_DIR" >&2
    exit 1
fi

info "Running headless tests on ${#TEST_CUBINS[@]} cubin(s)..."
echo ""

PASS_COUNT=0
FAIL_COUNT=0
FAILED_CUBINS=()

for CUBIN in "${TEST_CUBINS[@]}"; do
    CUBIN_NAME=$(basename "$CUBIN")
    LOG_FILE=$(mktemp /tmp/ghidra_ci_XXXXXX.log)

    # Run Ghidra headless: import the cubin and run DumpUnknown.java
    "$HEADLESS" "$GHIDRA_PROJECT_DIR" "$GHIDRA_PROJECT_NAME" \
        -import "$CUBIN" \
        -loader CubinLoader \
        -scriptPath "$PROJECT_DIR/scripts" \
        -postScript DumpUnknown.java \
        -deleteProject \
        >"$LOG_FILE" 2>&1 || true

    # DumpUnknown.java is expected to print a line like:
    #   UNKNOWN count: <N>
    UNKNOWN_LINE=$(grep -i "UNKNOWN count:" "$LOG_FILE" | tail -1 || true)
    UNKNOWN_COUNT=$(echo "$UNKNOWN_LINE" | grep -oE '[0-9]+' | tail -1 || true)
    UNKNOWN_COUNT="${UNKNOWN_COUNT:-0}"

    if [[ "$UNKNOWN_COUNT" -eq 0 ]]; then
        pass "$CUBIN_NAME — 0 UNKNOWN instructions"
        PASS_COUNT=$(( PASS_COUNT + 1 ))
    else
        fail "$CUBIN_NAME — $UNKNOWN_COUNT UNKNOWN instruction(s)"
        FAIL_COUNT=$(( FAIL_COUNT + 1 ))
        FAILED_CUBINS+=("$CUBIN_NAME ($UNKNOWN_COUNT UNKNOWNs)")
        # Show the relevant Ghidra log lines for debugging
        echo "  --- Ghidra log excerpt ---"
        grep -i "UNKNOWN\|ERROR\|WARN" "$LOG_FILE" | head -20 | sed 's/^/  /'
        echo "  --------------------------"
    fi

    rm -f "$LOG_FILE"
done

# ---------------------------------------------------------------------------
# 7. Summary
# ---------------------------------------------------------------------------

echo ""
echo "========================================"
echo "  CI Test Summary"
echo "========================================"
echo -e "  Passed : ${GREEN}${PASS_COUNT}${NC}"
echo -e "  Failed : ${RED}${FAIL_COUNT}${NC}"
echo ""

if [[ ${#FAILED_CUBINS[@]} -gt 0 ]]; then
    echo "  Failed cubins:"
    for item in "${FAILED_CUBINS[@]}"; do
        echo "    - $item"
    done
    echo ""
fi

if [[ "$FAIL_COUNT" -gt 0 ]]; then
    exit 1
fi

exit 0
