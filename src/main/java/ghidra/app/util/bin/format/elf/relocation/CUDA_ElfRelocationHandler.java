package ghidra.app.util.bin.format.elf.relocation;

import ghidra.app.util.bin.format.elf.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.mem.MemoryAccessException;
import ghidra.program.model.reloc.RelocationResult;
import ghidra.util.exception.NotFoundException;

/**
 * Relocation handler for NVIDIA CUDA (cubin) ELF binaries.
 *
 * CUDA binaries use architecture-specific relocation types that don't map
 * to standard ELF relocations. This handler prevents Ghidra from crashing
 * on unrecognized CUDA relocations by marking them as unsupported.
 */
public class CUDA_ElfRelocationHandler extends ElfRelocationHandler {

    @Override
    public boolean canRelocate(ElfHeader elfHeader) {
        return elfHeader.e_machine() == ElfConstants.EM_CUDA;
    }

    @Override
    protected RelocationResult relocate(ElfRelocationContext elfRelocationContext,
                                         ElfRelocation relocation,
                                         Address relocationAddress)
            throws MemoryAccessException, NotFoundException {
        // Mark all CUDA relocations as unsupported — they use CUDA-specific
        // types that we don't need to process for disassembly purposes.
        return RelocationResult.UNSUPPORTED;
    }
}
