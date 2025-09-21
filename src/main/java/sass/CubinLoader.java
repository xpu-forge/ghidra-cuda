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
 * Ghidra Loader for NVIDIA CUDA binary (cubin) files.
 *
 * Uses section-based loading (ignoring ELF program headers) to handle cubins
 * where multiple LOAD segments share VirtAddr 0. This avoids the address
 * overlap crash in Ghidra's standard ELF loader.
 */
public class CubinLoader extends AbstractLibrarySupportLoader {

    public static final String LOADER_NAME = "NVIDIA CUDA Binary (cubin)";
    public static final int EM_CUDA = 190;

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
            byte[] magic = reader.readByteArray(0, 4);
            if (magic[0] != 0x7F || magic[1] != 'E' || magic[2] != 'L' || magic[3] != 'F') {
                return loadSpecs;
            }
            int machineType = reader.readUnsignedShort(18);
            if (machineType == EM_CUDA) {
                LanguageCompilerSpecPair lcsp = new LanguageCompilerSpecPair(
                    "SASS:LE:64:sm_80", "nvcc");
                loadSpecs.add(new LoadSpec(this, 0, lcsp, true));
            }
        } catch (Exception e) {
            // Not a valid cubin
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
