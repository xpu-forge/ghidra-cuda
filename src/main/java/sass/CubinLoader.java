package sass;

import java.io.IOException;
import java.io.InputStream;
import java.util.*;

import ghidra.app.util.Option;
import ghidra.app.util.bin.BinaryReader;
import ghidra.app.util.bin.ByteProvider;
import ghidra.app.util.importer.MessageLog;
import ghidra.app.util.opinion.AbstractLibrarySupportLoader;
import ghidra.app.util.opinion.LoadSpec;
import ghidra.app.util.opinion.Loader;
import ghidra.framework.model.DomainObject;
import ghidra.program.model.address.*;
import ghidra.program.model.lang.LanguageCompilerSpecPair;
import ghidra.program.model.listing.Program;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.SourceType;
import ghidra.util.Msg;
import ghidra.util.exception.CancelledException;
import ghidra.util.task.TaskMonitor;

/**
 * Ghidra Loader for NVIDIA CUDA binary (cubin) files.
 *
 * Uses section-based loading (ignoring ELF program headers) to handle cubins
 * where multiple LOAD segments share VirtAddr 0. This avoids the address
 * overlap crash in Ghidra's standard ELF loader.
 */
public class CubinLoader extends AbstractLibrarySupportLoader {

    public static final String LOADER_NAME = "NVIDIA CUDA Binary (cubin)";
    public static final int EM_CUDA = 190;
    public static final int FATBIN_MAGIC = 0xBA55ED50;

    @Override
    public String getName() {
        return LOADER_NAME;
    }

    @Override
    public int getTierPriority() {
        return 40; // Higher priority than ElfLoader (50) for cubin files
    }

    @Override
    public Collection<LoadSpec> findSupportedLoadSpecs(ByteProvider provider) throws IOException {
        List<LoadSpec> loadSpecs = new ArrayList<>();
        try {
            BinaryReader reader = new BinaryReader(provider, true);
            if (provider.length() < 16) return loadSpecs;

            int first4 = reader.readInt(0);

            // Check for cubin (ELF with EM_CUDA)
            byte[] magic = reader.readByteArray(0, 4);
            if (magic[0] == 0x7F && magic[1] == 'E' && magic[2] == 'L' && magic[3] == 'F') {
                int machineType = reader.readUnsignedShort(18);
                if (machineType == EM_CUDA) {
                    int elfClass = reader.readUnsignedByte(4);
                    int flags = (elfClass == 2) ? reader.readInt(48) : reader.readInt(36);
                    int smCode = extractSmCode(flags);
                    String variant = getSmVariant(smCode);
                    if (variant == null) {
                        Msg.warn(this, "NVIDIA cubin for sm_" + smCode +
                            " is not supported: no grammar decodes that architecture");
                    }
                    if (variant != null) {
                        loadSpecs.add(new LoadSpec(this, 0,
                            new LanguageCompilerSpecPair("SASS:LE:64:" + variant, "nvcc"), true));
                    }
                }
            }
            // Check for fatbin (magic 0xBA55ED50)
            else if (first4 == FATBIN_MAGIC) {
                int bestSm = FatbinLoader.findBestSmVersion(reader);
                if (bestSm > 0) {
                    String variant = getSmVariant(bestSm);
                    if (variant != null) {
                        loadSpecs.add(new LoadSpec(this, 0,
                            new LanguageCompilerSpecPair("SASS:LE:64:" + variant, "nvcc"), true));
                    }
                }
            }
        } catch (Exception e) {
            // Not a valid cubin or fatbin
        }
        return loadSpecs;
    }

    @Override
    protected void load(Program program, Loader.ImporterSettings settings)
            throws CancelledException, IOException {

        ByteProvider provider = settings.provider();
        MessageLog log = settings.log();
        TaskMonitor monitor = settings.monitor();
        Memory memory = program.getMemory();
        BinaryReader reader = new BinaryReader(provider, true);

        // Check if this is a fatbin — delegate to FatbinLoader
        int first4 = reader.readInt(0);
        if (first4 == FATBIN_MAGIC) {
            try {
                FatbinLoader fatLoader = new FatbinLoader();
                fatLoader.loadFatbin(program, reader, monitor, log);
            } catch (IOException e) {
                throw e;
            } catch (Exception e) {
                throw new IOException("Fatbin load failed: " + e.getMessage(), e);
            }
            return;
        }

        try {
            int elfClass = reader.readUnsignedByte(4);
            boolean is64 = (elfClass == 2);

            long shoff;
            int shentsize, shnum, shstrndx;
            if (is64) {
                shoff = reader.readLong(40);
                shentsize = reader.readUnsignedShort(58);
                shnum = reader.readUnsignedShort(60);
                shstrndx = reader.readUnsignedShort(62);
            } else {
                shoff = reader.readInt(32) & 0xFFFFFFFFL;
                shentsize = reader.readUnsignedShort(46);
                shnum = reader.readUnsignedShort(48);
                shstrndx = reader.readUnsignedShort(50);
            }

            if (shoff == 0 || shnum == 0) {
                log.appendMsg("No section headers found in cubin");
                return;
            }

            // Read section name string table
            long strTabOff, strTabSize;
            if (is64) {
                strTabOff = reader.readLong(shoff + (long) shstrndx * shentsize + 24);
                strTabSize = reader.readLong(shoff + (long) shstrndx * shentsize + 32);
            } else {
                strTabOff = reader.readInt((int)(shoff + shstrndx * shentsize + 16)) & 0xFFFFFFFFL;
                strTabSize = reader.readInt((int)(shoff + shstrndx * shentsize + 20)) & 0xFFFFFFFFL;
            }
            byte[] strTab = reader.readByteArray(strTabOff, (int) strTabSize);

            AddressSpace globalSpace = program.getAddressFactory().getDefaultAddressSpace();
            AddressSpace constSpace = program.getAddressFactory().getAddressSpace("constmem");
            long textLoadAddr = 0;

            for (int i = 0; i < shnum; i++) {
                long shEntryOff = shoff + (long) i * shentsize;
                int nameIdx, shType;
                long shFlags, shAddr, shFileOff, shSize;

                if (is64) {
                    nameIdx = reader.readInt(shEntryOff);
                    shType = reader.readInt(shEntryOff + 4);
                    shFlags = reader.readLong(shEntryOff + 8);
                    shAddr = reader.readLong(shEntryOff + 16);
                    shFileOff = reader.readLong(shEntryOff + 24);
                    shSize = reader.readLong(shEntryOff + 32);
                } else {
                    nameIdx = reader.readInt((int) shEntryOff);
                    shType = reader.readInt((int) shEntryOff + 4);
                    shFlags = reader.readInt((int) shEntryOff + 8) & 0xFFFFFFFFL;
                    shAddr = reader.readInt((int) shEntryOff + 12) & 0xFFFFFFFFL;
                    shFileOff = reader.readInt((int) shEntryOff + 16) & 0xFFFFFFFFL;
                    shSize = reader.readInt((int) shEntryOff + 20) & 0xFFFFFFFFL;
                }

                String name = readString(strTab, nameIdx);
                if (shSize == 0 || shType == 0) continue;

                if (name.startsWith(".text")) {
                    byte[] data = reader.readByteArray(shFileOff, (int) shSize);
                    Address addr = globalSpace.getAddress(textLoadAddr);
                    InputStream is = new java.io.ByteArrayInputStream(data);
                    MemoryBlock block = memory.createInitializedBlock(
                        name, addr, is, data.length, monitor, false);
                    block.setRead(true);
                    block.setWrite(false);
                    block.setExecute(true);

                    if (name.length() > 6) {
                        String kernelName = name.substring(6);
                        program.getSymbolTable().createLabel(addr, kernelName, SourceType.IMPORTED);
                        try {
                            program.getFunctionManager().createFunction(
                                kernelName, addr,
                                new AddressSet(addr, addr.add(shSize - 1)),
                                SourceType.IMPORTED);
                        } catch (Exception e) {
                            log.appendMsg("Function creation: " + e.getMessage());
                        }
                    }
                    textLoadAddr += shSize;
                    textLoadAddr = (textLoadAddr + 0xFF) & ~0xFFL;
                    log.appendMsg("Loaded: " + name + " (" + shSize + " bytes) at " + addr);

                } else if (name.startsWith(".nv.constant0") && constSpace != null) {
                    byte[] data = reader.readByteArray(shFileOff, (int) shSize);
                    Address addr = constSpace.getAddress(0);
                    try {
                        InputStream is = new java.io.ByteArrayInputStream(data);
                        MemoryBlock block = memory.createInitializedBlock(
                            name, addr, is, data.length, monitor, false);
                        block.setRead(true);
                        block.setWrite(false);
                        block.setExecute(false);
                        log.appendMsg("Loaded: " + name + " → constmem (" + shSize + " bytes)");
                    } catch (Exception e) {
                        log.appendMsg("Could not load " + name + ": " + e.getMessage());
                    }

                } else if (name.startsWith(".nv.info")) {
                    // Load .nv.info sections so the CubinAnalyzer can parse them
                    byte[] data = reader.readByteArray(shFileOff, (int) shSize);
                    try {
                        // Use overlay space with section name to avoid address conflicts
                        InputStream is = new java.io.ByteArrayInputStream(data);
                        MemoryBlock block = memory.createInitializedBlock(
                            name, globalSpace.getAddress(0), is, data.length, monitor, true);
                        block.setRead(true);
                        block.setWrite(false);
                        block.setExecute(false);
                        log.appendMsg("Loaded: " + name + " (" + shSize + " bytes)");
                    } catch (Exception e) {
                        log.appendMsg("Could not load " + name + ": " + e.getMessage());
                    }
                } else if (name.startsWith(".nv.shared")) {
                    log.appendMsg("Shared memory: " + name + " (" + shSize + " bytes)");
                }
            }
        } catch (Exception e) {
            throw new IOException("Failed to load cubin: " + e.getMessage(), e);
        }
    }

    /**
     * Pull the compute-capability code out of e_flags. NVCC's layout varies:
     *   - CUDA 11 / sm_80–sm_90: SM code in byte 0 (low), repeated in byte 2.
     *   - CUDA 12 / sm_100+:     SM code in byte 1; byte 0 carries a sub-arch
     *     / format version. (Observed: 0x06006402 for sm_100 cubins.)
     *
     * We try byte 0 first; if it doesn't map to a known SM, fall back to
     * byte 1, then byte 2. The first byte that maps to a recognized SM
     * (>= 0x32 / Maxwell) wins.
     */
    static int extractSmCode(int flags) {
        int b0 = flags & 0xFF;
        int b1 = (flags >> 8) & 0xFF;
        int b2 = (flags >> 16) & 0xFF;
        // Prefer byte 0 when it's clearly a real SM; otherwise try byte 1.
        if (b0 >= 0x32) return b0;
        if (b1 >= 0x32) return b1;
        if (b2 >= 0x32) return b2;
        return b0;  // surface byte 0 even if unrecognized so the rejection log makes sense
    }

    /**
     * Map SM code from ELF flags to language variant name, or null if unsupported.
     * SM code equals the compute capability as a hex integer (so sm_80 = 0x50 =
     * 80 decimal, sm_75 = 0x4B, sm_100 = 0x64).
     *
     * Coverage:
     *   - sm_60 (Pascal):             sass_sm60 grammar (64-bit instruction encoding)
     *   - sm_61/62 (Pascal):          sass_sm61 grammar (sm_60 plus IDP)
     *   - sm_70 (Volta):              sass_sm70 grammar (128-bit format)
     *   - sm_72 (Volta):              sass_sm72 grammar (sm_70 plus the forms nvdisasm accepts only for SM72)
     *   - sm_75 (Turing):             sass_sm75 grammar (Volta + IMMA)
     *   - sm_80 (Ampere):             sass_sm80 grammar
     *   - sm_86/87 (Ampere):          sass_sm86 grammar (one encoding for both)
     *   - sm_89 (Ada Lovelace):       sass_sm89 grammar
     *   - sm_90/90a (Hopper):         sass_sm90 grammar (TMA, wgmma, mbarrier)
     *   - sm_88 (Ampere):             sass_sm86 grammar (nvdisasm renders every
     *                                 sm_86 seed word identically under sm_88)
     *   - sm_100/101/103/120 (Blackwell): own grammars (tcgen05, UMMA, FP8/6/4);
     *     sm_121 uses the sm_120 grammar, sm_110 (CUDA 13's name for sm_101)
     *     the sm_101 grammar
     *   - sm_107 and Blackwell codes not listed: rejected. sm_107 is its own
     *     instruction set (no graphics instructions, renamed UBLK* forms);
     *     neither the sm_101 nor the sm_103 grammar reads it correctly.
     *   - sm_50 (Maxwell):            sass_sm50 grammar (Pascal hand-written + generated)
     *   - sm_52/53 (Maxwell):         sass_sm52 grammar (Pascal hand-written + generated)
     *   - Kepler and earlier:         not supported.
     */
    static String getSmVariant(int smCode) {
        // Blackwell codes are matched exactly: CUDA 13 added codes (sm_107,
        // sm_110) between the ones probed, and one that is not listed here
        // has no grammar known to read it the way nvdisasm does. Opening it
        // with the nearest grammar would misdisassemble it silently.
        if (smCode > 0x79) return null;            // newer than sm_121: not probed
        if (smCode == 0x79) return "sm_121";      // Blackwell (sm_121, GB10)
        if (smCode == 0x78) return "sm_120";      // Blackwell (sm_120, consumer)
        if (smCode == 0x6E) return "sm_110";      // Thor (CUDA 13's name for sm_101)
        if (smCode == 0x67) return "sm_103";      // Blackwell Ultra (sm_103)
        if (smCode == 0x65) return "sm_101";      // Blackwell (sm_101, Thor)
        if (smCode == 0x64) return "sm_100";      // Blackwell (sm_100)
        if (smCode > 0x63) return null;            // sm_107 and other unprobed codes
        if (smCode >= 0x5A) return "sm_90";       // Hopper (sm_90, sm_90a)
        if (smCode >= 0x59) return "sm_89";       // Ada Lovelace (sm_89)
        if (smCode >= 0x58) return "sm_88";       // Ampere (sm_88; sm_86 encoding)
        if (smCode >= 0x57) return "sm_87";       // Ampere (sm_87, Jetson Orin)
        if (smCode >= 0x56) return "sm_86";       // Ampere variant (sm_86)
        if (smCode >= 0x50) return "sm_80";       // Ampere base (sm_80)
        if (smCode >= 0x4B) return "sm_75";       // Turing (sm_75)
        if (smCode >= 0x48) return "sm_72";       // Volta (sm_72, Xavier)
        if (smCode >= 0x46) return "sm_70";       // Volta (sm_70)
        if (smCode >= 0x3E) return "sm_62";       // Pascal (sm_62: Tegra X2)
        if (smCode >= 0x3D) return "sm_61";       // Pascal (sm_61: adds IDP)
        if (smCode >= 0x3C) return "sm_60";       // Pascal (sm_60)
        if (smCode >= 0x35) return "sm_53";       // Maxwell (sm_53: Tegra X1)
        if (smCode >= 0x34) return "sm_52";       // Maxwell (sm_52)
        if (smCode >= 0x32) return "sm_50";       // Maxwell (sm_50)
        return null;                               // Kepler and earlier: not supported
    }

    private String readString(byte[] data, int offset) {
        if (offset < 0 || offset >= data.length) return "";
        StringBuilder sb = new StringBuilder();
        for (int i = offset; i < data.length && data[i] != 0; i++) {
            sb.append((char) data[i]);
        }
        return sb.toString();
    }

    @Override
    public List<Option> getDefaultOptions(ByteProvider provider, LoadSpec loadSpec,
                                          DomainObject domainObject, boolean isLoadIntoProgram,
                                          boolean isAddToProgram) {
        return new ArrayList<>();
    }

    @Override
    public String validateOptions(ByteProvider provider, LoadSpec loadSpec,
                                 List<Option> options, Program program) {
        return null;
    }
}
