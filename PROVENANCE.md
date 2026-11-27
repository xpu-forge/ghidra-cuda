<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# Provenance

This file describes how the instruction encodings in this module are checked
and how corrections to them should be recorded. For a reverse-engineering
project that matters more than it does in most codebases, so that anyone
correcting an encoding knows what the original claim rested on.

## The probe tools

The tools in `tools/probe/` work by black-box observation of NVIDIA's own
disassembler, `nvdisasm`, run as a command-line tool and used as an oracle:

1. Take a seed instruction word, either from `nvcc` output or synthesised.
2. Give `nvdisasm --binary` the word, then the word with each single bit
   flipped, and record which part of the printed text each bit changes.
3. Group bits into fields, enumerate or fit each field's values, and emit
   SLEIGH constructors.
4. Check each constructor against random words before it is kept.

`tools/probe/README.md` describes the method in full. Some hand-written
constructors were checked the same way; those not yet checked are tagged
`needs verification`. Some semantics (p-code) were also checked by running
instructions on NVIDIA GPUs.

`nvdisasm` itself was never disassembled, decompiled or patched, and no part
of it is in this repository.

## Test binaries

The test cubins are `nvcc` output of this repository's own kernels in
`test/cuda/`, a synthesised fixture (`test/cubins/synthetic_test.cubin`), or
files from the MIT-licensed projects listed in
`test/cubins/THIRD_PARTY_LICENSES.md`, whose licence texts are reproduced
there.

## References

- [NVIDIA CUDA Binary Utilities](https://docs.nvidia.com/cuda/cuda-binary-utilities/)
- [CuAssembler](https://github.com/cloudcores/CuAssembler) — MIT
- [AmpItUp](https://handmade.network/p/691/ampitup/blog/p/9034-iadd3_binary_encoding_breakdown)

## Licence

This module is AGPL-3.0-or-later; see LICENSE.

## Validation status

Decode output is checked in CI against cubins compiled from this
repository's test kernels. Coverage, the measured agreement with `nvdisasm`,
and the per-architecture caveats are in the README and `docs/ACCURACY.md`.

## Contributing

Anyone adding or correcting an encoding must say how they established it —
see CONTRIBUTING.md. Contributions derived from differently-licensed projects
may require an attribution notice, and in some cases cannot be accepted.
