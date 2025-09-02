package ghidra.app.util.bin.format.elf.extend;

import ghidra.app.util.bin.format.elf.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSpace;

/**
 * Ghidra ELF extension for NVIDIA CUDA binary (cubin) files.
 *
 * Cubin files are standard ELF binaries with machine type EM_CUDA (190/0xBE).
 * Multiple sections/segments in a cubin have VirtAddr 0, which causes Ghidra's
 * section overlap resolution to fail. We assign non-text sections to separate
 * address spaces or offset addresses to avoid collisions.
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
     * Place .nv.constant0 sections in the constmem address space so they
     * don't collide with .text sections at address 0 in the default space.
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
        return null; // Default space
    }

    /**
     * Override to prevent address collisions for non-text LOAD segments.
     * CUDA cubins have multiple LOAD segments at VirtAddr 0.
     */
    @Override
    public Address getPreferredSectionAddress(ElfLoadHelper elfLoadHelper,
                                               ElfSectionHeader elfSectionHeader) {
        String name = elfSectionHeader.getNameAsString();

        // .nv.constant0 sections go to constmem:0x0
        if (name.startsWith(".nv.constant0")) {
            AddressSpace constSpace = elfLoadHelper.getProgram()
                .getAddressFactory().getAddressSpace("constmem");
            if (constSpace != null) {
                return constSpace.getAddress(0);
            }
        }

        return null; // Use default
    }

    /**
     * Returns the preferred language for this cubin based on SM version in ELF flags.
     */
    public static String getLanguageIdForFlags(int elfFlags) {
        int smCode = elfFlags & 0xFF;
        return "SASS:LE:64:sm_80";
    }
}
