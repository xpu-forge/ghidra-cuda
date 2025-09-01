package ghidra.app.util.bin.format.elf.extend;

import ghidra.app.util.bin.format.elf.*;

/**
 * Ghidra ELF extension for NVIDIA CUDA binary (cubin) files.
 *
 * Cubin files are standard ELF binaries with machine type EM_CUDA (190/0xBE).
 * They contain compiled GPU kernels as SASS machine code in .text sections,
 * kernel parameters in .nv.constant0 sections, and metadata in .nv.info sections.
 *
 * This extension is discovered automatically by Ghidra's ClassSearcher via the
 * ExtensionPoint.manifest file. It hooks into the standard ELF loader to provide
 * CUDA-specific handling and SM version detection.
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
     * Returns the preferred language for this cubin based on SM version in ELF flags.
     *
     * SM version encoding in e_flags (pre-Blackwell):
     *   sm_version = e_flags & 0xFF
     *   EF_CUDA_SM80 = 0x50 (decimal 80)
     *   EF_CUDA_SM86 = 0x56
     *   EF_CUDA_SM90 = 0x5A
     */
    public static String getLanguageIdForFlags(int elfFlags) {
        int smCode = elfFlags & 0xFF;
        // sm_80 family: 0x50 (sm_80) through 0x59 (sm_89)
        // sm_90 family: 0x5A+
        // Default to sm_80 for now
        return "SASS:LE:64:sm_80";
    }
}
