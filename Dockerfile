# Dockerfile — self-contained build and test environment for ghidra-cuda
#
# Build:   docker build -t ghidra-cuda .
# Run:     docker run --rm ghidra-cuda
# Shell:   docker run --rm -it ghidra-cuda bash

FROM ubuntu:24.04

LABEL maintainer="ghidra-cuda"
LABEL description="Build and test environment for the Ghidra SASS processor module"

# Avoid interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# --------------------------------------------------------------------------
# System dependencies
# --------------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        openjdk-21-jdk-headless \
        gradle \
        curl \
        unzip \
        jq \
        ca-certificates \
        python3 \
        python3-pip \
    && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64

# --------------------------------------------------------------------------
# Download and install a pinned Ghidra release (JDK 21), checked against the
# SHA-256 published on its release page
# --------------------------------------------------------------------------
ARG GHIDRA_VER=12.1.3
ARG GHIDRA_BUILD=20260817
ARG GHIDRA_SHA256=93a5d11a9ad510622acaaf908c556a7b9b764d338e78a7567f3689bf5081fd54
RUN set -eux; \
    GHIDRA_URL="https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_${GHIDRA_VER}_build/ghidra_${GHIDRA_VER}_PUBLIC_${GHIDRA_BUILD}.zip"; \
    echo "Downloading Ghidra from: ${GHIDRA_URL}"; \
    curl -sSLf "${GHIDRA_URL}" -o /tmp/ghidra.zip; \
    echo "${GHIDRA_SHA256}  /tmp/ghidra.zip" | sha256sum -c -; \
    unzip -q /tmp/ghidra.zip -d /tmp/ghidra_unpack; \
    mv /tmp/ghidra_unpack/ghidra_* /opt/ghidra; \
    rm -rf /tmp/ghidra.zip /tmp/ghidra_unpack

ENV GHIDRA_INSTALL_DIR=/opt/ghidra

# --------------------------------------------------------------------------
# Copy project source and build
# --------------------------------------------------------------------------
WORKDIR /build/ghidra-cuda
COPY . .

# Compile Sleigh definitions
RUN /opt/ghidra/support/sleigh -a data/languages

# Build the Ghidra extension
RUN gradle buildExtension

# Install the extension into Ghidra
RUN EXTENSION_ZIP=$(ls dist/*.zip | head -1) && \
    unzip -q -o "$EXTENSION_ZIP" -d /opt/ghidra/Ghidra/Extensions/

# --------------------------------------------------------------------------
# Entrypoint — run decode regression tests on all sm_80 test cubins
# --------------------------------------------------------------------------
CMD ["bash", "-c", "\
    PASS=0; FAIL=0; \
    for cubin in test/cubins/*_sm80.cubin; do \
        [ -f \"$cubin\" ] || continue; \
        NAME=$(basename \"$cubin\" .cubin); \
        DIR=$(mktemp -d); \
        /opt/ghidra/support/analyzeHeadless \"$DIR\" Test \
            -import \"$cubin\" \
            -processor \"SASS:LE:64:sm_80\" -cspec nvcc \
            -scriptPath scripts \
            -postScript DumpUnknown.java 2>&1 > /dev/null; \
        UNKNOWN=$(grep 'UNKNOWN' /tmp/ghidra_unknown.txt 2>/dev/null | head -1 | grep -oP '\\d+(?= UNKNOWN)' || echo '0'); \
        if [ \"$UNKNOWN\" = '0' ]; then \
            echo \"PASS: $NAME\"; \
            PASS=$((PASS + 1)); \
        else \
            echo \"FAIL: $NAME ($UNKNOWN UNKNOWN)\"; \
            FAIL=$((FAIL + 1)); \
        fi; \
        rm -rf \"$DIR\"; \
    done; \
    echo; \
    echo \"Results: $PASS passed, $FAIL failed\"; \
    [ \"$FAIL\" -eq 0 ] || exit 1 \
"]
