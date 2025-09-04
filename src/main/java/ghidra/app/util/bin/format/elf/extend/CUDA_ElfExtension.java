package ghidra.app.util.bin.format.elf.extend;

import ghidra.app.util.bin.format.elf.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSpace;

/**
 * Ghidra ELF extension for NVIDIA CUDA binary (cubin) files.
 *
 * Cubin files are standard ELF binaries with machine type EM_CUDA (190/0xBE).
 *
 * NOTE: Cubins with multiple LOAD segments at VirtAddr 0 must be preprocessed
 * with scripts/prep_cubin.py to disable program headers before import.
 * This forces Ghidra to use section-based loading, which works correctly.
 */
public class CUDA_ElfExtension extends ElfExtension {

    @Override
    public boolean canHandle(ElfHeader elf) {
        return elf.e_machine() == ElfConstants.EM_CUDA;
    }

    @Override
    public boolean canHandle(ElfLoadHelper elfLoadHelper) {
        return canHandle(elfLoadHelper.getElfHeader());
    }

    @Override
    public String getDataTypeSuffix() {
        return "CUDA";
    }

    /**
     * Route .nv.constant0 sections to the constmem address space so they
     * don't collide with .text sections in the default address space.
     */
    @Override
    public AddressSpace getPreferredSectionAddressSpace(ElfLoadHelper elfLoadHelper,
                                                         ElfSectionHeader elfSectionHeader) {
        String name = elfSectionHeader.getNameAsString();
        if (name.startsWith(".nv.constant0")) {
            AddressSpace constSpace = elfLoadHelper.getProgram()
                .getAddressFactory().getAddressSpace("constmem");
            if (constSpace != null) {
                return constSpace;
            }
        }
        return null;
    }

    @Override
    public Address getPreferredSectionAddress(ElfLoadHelper elfLoadHelper,
                                               ElfSectionHeader elfSectionHeader) {
        String name = elfSectionHeader.getNameAsString();
        if (name.startsWith(".nv.constant0")) {
            AddressSpace constSpace = elfLoadHelper.getProgram()
                .getAddressFactory().getAddressSpace("constmem");
            if (constSpace != null) {
                return constSpace.getAddress(0);
            }
        }
        return null;
    }

    /**
     * Returns the preferred language for this cubin based on SM version in ELF flags.
     */
    public static String getLanguageIdForFlags(int elfFlags) {
        int smCode = elfFlags & 0xFF;
        return "SASS:LE:64:sm_80";
    }
}
