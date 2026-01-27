<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# Provenance

This file records where the instruction encodings in this module came from.
For a reverse-engineering project that matters more than it does in most
codebases, both for licence hygiene and so that anyone correcting an encoding
knows what the original claim rested on.

## How the encodings were derived

**NVIDIA SASS.** Encodings were established by nvcc --cubin across
sm_60-sm_120, cross-checked against nvdisasm.

## References

The projects and documents below are listed for the reader's benefit and to
acknowledge the work.

- [NVIDIA CUDA Binary Utilities](https://docs.nvidia.com/cuda/cuda-binary-utilities/)
- [CuAssembler](https://github.com/cloudcores/CuAssembler) — MIT
- [AmpItUp](https://handmade.network/p/691/ampitup/blog/p/9034-iadd3_binary_encoding_breakdown)

## Licence

This module is AGPL-3.0-or-later; see LICENSE.

## Validation status

This module is validated: its decode output is checked against real,
toolchain-produced binaries in CI. See the README for current coverage.

## Contributing

Anyone adding or correcting an encoding must say how they established it —
see CONTRIBUTING.md. Contributions derived from differently-licensed projects
may require an attribution notice, and in some cases cannot be accepted.
