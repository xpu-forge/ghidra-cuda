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
import ghidra.util.exception.CancelledException;
import ghidra.util.task.TaskMonitor;

/**
 * Ghidra Loader for NVIDIA CUDA fatbin files.
 *
 * A fatbin is a container that holds one or more embedded cubins (for different
 * SM architectures) plus optional PTX code. Fatbins appear as:
 * - Standalone .fatbin files
 * - Embedded in host executables (.nv_fatbin section)
 *
 * This loader finds the best SM match from the embedded cubins and loads it
 * using the same section-based approach as CubinLoader.
 *
 * Fatbin header format:
 *   magic (4 bytes): 0xBA55ED50
 *   version (2 bytes): 0x0001
 *   headerSize (2 bytes): size of this header
 *   fatSize (8 bytes): total size of entries after header
 *
 * Entry format (repeated):
 *   kind (2 bytes): 1=PTX, 2=ELF/cubin
 *   unknown (2 bytes)
 *   headerSize (4 bytes): size of this entry header
 *   padded_payload_size (8 bytes): payload size (padded to alignment)
 *   unknown (4 bytes)
 *   smVersion (4 bytes): SM version code
 *   ... more fields ...
 *   [payload data follows entry header]
 */
public class FatbinLoader extends AbstractLibrarySupportLoader {

    public static final String LOADER_NAME = "NVIDIA CUDA Fatbin";
    public static final int FATBIN_MAGIC = 0xBA55ED50;
    public static final int FATBIN_MAGIC_OLD = 0x1EE55A01;
    public static final int EM_CUDA = 190;

    // Entry kind codes
    public static final int KIND_PTX = 1;
    public static final int KIND_ELF = 2;

    @Override
    public String getName() {
        return LOADER_NAME;
    }

    @Override
    public int getTierPriority() {
        return 39; // Higher priority than CubinLoader (40) and ElfLoader (50)
    }

    @Override
    public Collection<LoadSpec> findSupportedLoadSpecs(ByteProvider provider) throws IOException {
        List<LoadSpec> loadSpecs = new ArrayList<>();
        try {
            BinaryReader reader = new BinaryReader(provider, true); // little-endian
            if (provider.length() < 16) return loadSpecs;

            int magic = reader.readInt(0);
            if (magic != FATBIN_MAGIC && magic != FATBIN_MAGIC_OLD) {
                return loadSpecs;
            }

            // Parse entries to find the best SM version
            int bestSm = findBestSmVersion(reader);
            if (bestSm > 0) {
                String variant = CubinLoader.getSmVariant(bestSm);
                if (variant != null) {
                    LanguageCompilerSpecPair lcsp = new LanguageCompilerSpecPair(
                        "SASS:LE:64:" + variant, "nvcc");
                    loadSpecs.add(new LoadSpec(this, 0, lcsp, true));
                }
            }
        } catch (Exception e) {
            // Not a valid fatbin
        }
        return loadSpecs;
    }

    @Override
    protected void load(Program program, Loader.ImporterSettings settings)
            throws CancelledException, IOException {

        ByteProvider provider = settings.provider();
        MessageLog log = settings.log();
        TaskMonitor monitor = settings.monitor();
        BinaryReader reader = new BinaryReader(provider, true);

        try {
            int magic = reader.readInt(0);
            if (magic != FATBIN_MAGIC && magic != FATBIN_MAGIC_OLD) {
                throw new IOException("Not a fatbin file");
            }

            int headerSize = reader.readUnsignedShort(6);
            if (headerSize < 8) headerSize = 16;

            // Find the best cubin entry
            FatbinEntry best = findBestCubinEntry(reader, headerSize);
            if (best == null) {
                throw new IOException("No suitable cubin found in fatbin");
            }

            log.appendMsg("Fatbin: loading cubin for sm_" + best.smVersion +
                " at offset 0x" + Long.toHexString(best.dataOffset) +
                " (" + best.dataSize + " bytes)");

            // Extract the cubin bytes and load them using CubinLoader's approach
            byte[] cubinData = reader.readByteArray(best.dataOffset, (int) best.dataSize);
            loadCubinData(program, cubinData, monitor, log);

        } catch (CancelledException e) {
            throw e;
        } catch (IOException e) {
            throw e;
        } catch (Exception e) {
            throw new IOException("Failed to load fatbin: " + e.getMessage(), e);
        }
    }

    /**
     * Load a fatbin from a BinaryReader (called by CubinLoader for delegation).
     */
    public void loadFatbin(Program program, BinaryReader reader,
                            TaskMonitor monitor, MessageLog log) throws Exception {
        int headerSize = reader.readUnsignedShort(6);
        if (headerSize < 8) headerSize = 16;

        FatbinEntry best = findBestCubinEntry(reader, headerSize);
        if (best == null) {
            throw new IOException("No suitable cubin found in fatbin");
        }

        log.appendMsg("Fatbin: loading cubin for sm_" + best.smVersion +
            " at offset 0x" + Long.toHexString(best.dataOffset) +
            " (" + best.dataSize + " bytes)");

        byte[] cubinData = reader.readByteArray(best.dataOffset, (int) best.dataSize);
        loadCubinData(program, cubinData, monitor, log);
    }

    /**
     * Scan fatbin entries to find the highest SM version cubin.
     */
    static int findBestSmVersion(BinaryReader reader) throws IOException {
        int headerSize = reader.readUnsignedShort(6);
        if (headerSize < 8) headerSize = 16;

        long pos = headerSize;
        long fileSize = reader.length();
        int bestSm = 0;

        while (pos + 24 < fileSize) {
            int kind = reader.readUnsignedShort(pos);
            int entryHeaderSize = reader.readInt(pos + 4);
            long payloadSize = reader.readLong(pos + 8);

            if (entryHeaderSize < 24 || entryHeaderSize > 4096) break;
            if (payloadSize < 0 || pos + entryHeaderSize + payloadSize > fileSize) break;

            if (kind == KIND_ELF) {
                int smVersion = reader.readInt(pos + 28);
                if (smVersion > bestSm && CubinLoader.getSmVariant(smVersion) != null) {
                    bestSm = smVersion;
                }
            }

            pos += entryHeaderSize + payloadSize;
            // Align to 8 bytes
            pos = (pos + 7) & ~7L;
        }

        return bestSm;
    }

    /**
     * Find the best cubin entry: the highest SM version with a grammar.
     * An entry for an unsupported SM (sm_107, say) is skipped, not chosen.
     */
    private FatbinEntry findBestCubinEntry(BinaryReader reader, int fatHeaderSize)
            throws IOException {
        long pos = fatHeaderSize;
        long fileSize = reader.length();
        FatbinEntry best = null;

        while (pos + 24 < fileSize) {
            int kind = reader.readUnsignedShort(pos);
            int entryHeaderSize = reader.readInt(pos + 4);
            long payloadSize = reader.readLong(pos + 8);

            if (entryHeaderSize < 24 || entryHeaderSize > 4096) break;
            if (payloadSize <= 0 || pos + entryHeaderSize + payloadSize > fileSize) break;

            if (kind == KIND_ELF) {
                int smVersion = reader.readInt(pos + 28);
                long dataOffset = pos + entryHeaderSize;
                long dataSize = payloadSize;

                // Verify it's actually an ELF
                if (dataSize > 4) {
                    byte[] elfMagic = reader.readByteArray(dataOffset, 4);
                    if (elfMagic[0] == 0x7F && elfMagic[1] == 'E' &&
                        elfMagic[2] == 'L' && elfMagic[3] == 'F') {
                        if (CubinLoader.getSmVariant(smVersion) != null &&
                                (best == null || smVersion > best.smVersion)) {
                            best = new FatbinEntry(smVersion, dataOffset, dataSize);
                        }
                    }
                }
            }

            pos += entryHeaderSize + payloadSize;
            pos = (pos + 7) & ~7L;
        }

        return best;
    }

    /**
     * Load cubin data using the same section-based approach as CubinLoader.
     */
    private void loadCubinData(Program program, byte[] cubinData,
                                TaskMonitor monitor, MessageLog log) throws Exception {
        BinaryReader reader = new BinaryReader(
            new ghidra.app.util.bin.ByteArrayProvider(cubinData), true);

        Memory memory = program.getMemory();
        AddressSpace globalSpace = program.getAddressFactory().getDefaultAddressSpace();
        AddressSpace constSpace = program.getAddressFactory().getAddressSpace("constmem");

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

        if (shoff == 0 || shnum == 0) return;

        long strTabOff, strTabSize;
        if (is64) {
            strTabOff = reader.readLong(shoff + (long) shstrndx * shentsize + 24);
            strTabSize = reader.readLong(shoff + (long) shstrndx * shentsize + 32);
        } else {
            strTabOff = reader.readInt((int)(shoff + shstrndx * shentsize + 16)) & 0xFFFFFFFFL;
            strTabSize = reader.readInt((int)(shoff + shstrndx * shentsize + 20)) & 0xFFFFFFFFL;
        }
        byte[] strTab = reader.readByteArray(strTabOff, (int) strTabSize);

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
                log.appendMsg("Loaded: " + name + " (" + shSize + " bytes)");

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
                byte[] data = reader.readByteArray(shFileOff, (int) shSize);
                try {
                    InputStream is = new java.io.ByteArrayInputStream(data);
                    MemoryBlock block = memory.createInitializedBlock(
                        name, globalSpace.getAddress(0), is, data.length, monitor, true);
                    block.setRead(true);
                    block.setWrite(false);
                    block.setExecute(false);
                } catch (Exception e) {
                    // Overlay conflict — ignore
                }
            }
        }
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

    /** Internal class to represent a cubin entry in the fatbin. */
    private static class FatbinEntry {
        final int smVersion;
        final long dataOffset;
        final long dataSize;

        FatbinEntry(int smVersion, long dataOffset, long dataSize) {
            this.smVersion = smVersion;
            this.dataOffset = dataOffset;
            this.dataSize = dataSize;
        }
    }
}
