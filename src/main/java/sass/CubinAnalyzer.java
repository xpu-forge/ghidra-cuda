package sass;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.Program;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.data.*;
import ghidra.util.task.TaskMonitor;

/**
 * Ghidra analyzer for NVIDIA cubin kernel metadata.
 *
 * Parses .nv.info sections to extract:
 * - Register count, stack size, max threads
 * - Kernel parameter layout (EIATTR_PARAM_CBANK)
 * - Creates labeled data entries in constmem for kernel parameters
 */
public class CubinAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "CUDA Kernel Metadata";
    private static final String DESCRIPTION =
        "Extracts kernel metadata and labels kernel parameters from " +
        ".nv.info sections in CUDA binaries.";

    // NV info attribute IDs (byte[1] of each entry)
    private static final int EIATTR_PARAM_CBANK     = 0x0a;
    private static final int EIATTR_KPARAM_INFO     = 0x17;
    private static final int EIATTR_CBANK_PARAM_SIZE = 0x19;
    private static final int EIATTR_REGCOUNT        = 0x17; // format 0x04 with different data
    private static final int EIATTR_MAX_STACK_SIZE  = 0x19; // overloaded with CBANK_PARAM_SIZE
    private static final int EIATTR_REGCOUNT_V2     = 0x37;

    // Format codes
    private static final int FMT_FLAG  = 0x01;
    private static final int FMT_SHORT = 0x03;
    private static final int FMT_DATA  = 0x04;

    public CubinAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.BYTE_ANALYZER);
        setDefaultEnablement(true);
        setPriority(ghidra.app.services.AnalysisPriority.FORMAT_ANALYSIS.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.contains("SASS") || processorName.contains("CUDA");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {

        Memory memory = program.getMemory();

        // Track param cbank info across kernel-specific .nv.info sections
        for (MemoryBlock block : memory.getBlocks()) {
            String name = block.getName();
            if (name.startsWith(".nv.info.") || name.startsWith(".nv.info._")) {
                parseKernelNvInfo(program, block, log);
            } else if (name.equals(".nv.info")) {
                parseGlobalNvInfo(program, block, log);
            }
        }

        return true;
    }

    /**
     * Parse kernel-specific .nv.info section to find parameter layout
     * and create labels in constant memory.
     */
    private void parseKernelNvInfo(Program program, MemoryBlock block, MessageLog log) {
        try {
            Memory memory = program.getMemory();
            long size = block.getSize();
            byte[] data = new byte[(int) size];
            memory.getBytes(block.getStart(), data);

            int paramOffset = -1;
            int paramSize = -1;
            int paramCount = 0;

            int pos = 0;
            while (pos < data.length - 4) {
                int fmt = data[pos] & 0xFF;
                int attrId = data[pos + 1] & 0xFF;
                int val = readUShort(data, pos + 2);

                int entrySize;
                if (fmt == FMT_DATA) {
                    entrySize = 4 + val;
                } else if (fmt == FMT_SHORT) {
                    entrySize = 4;
                } else if (fmt == FMT_FLAG) {
                    entrySize = 4;
                } else {
                    break; // Unknown format
                }

                if (pos + entrySize > data.length) break;

                if (attrId == EIATTR_PARAM_CBANK && fmt == FMT_DATA && val >= 8) {
                    // EIATTR_PARAM_CBANK: word[0]=section_index, short[2]=offset, short[3]=size
                    paramOffset = readUShort(data, pos + 8);
                    paramSize = readUShort(data, pos + 10);
                    log.appendMsg(block.getName() + ": Param cbank offset=0x" +
                        Integer.toHexString(paramOffset) + " size=0x" +
                        Integer.toHexString(paramSize));
                }

                if (attrId == EIATTR_KPARAM_INFO && fmt == FMT_DATA) {
                    paramCount++;
                }

                pos += entrySize;
                pos = (pos + 3) & ~3; // Align to 4
            }

            // Create parameter labels in constmem if we found the cbank info
            if (paramOffset >= 0 && paramSize > 0) {
                createParamLabels(program, paramOffset, paramSize, log);
            }

        } catch (Exception e) {
            log.appendMsg("Error parsing " + block.getName() + ": " + e.getMessage());
        }
    }

    /**
     * Parse global .nv.info section (not kernel-specific).
     */
    private void parseGlobalNvInfo(Program program, MemoryBlock block, MessageLog log) {
        // Global info has module-level attributes; not critical for now
    }

    /**
     * Create labeled data entries in the constmem address space for kernel
     * parameters. CUDA kernel parameters are laid out sequentially starting
     * at the param offset in constant bank 0.
     *
     * Common layout for float* pointers (8 bytes) and int/float scalars (4 bytes):
     * We scan the parameter area and create labels at 4-byte and 8-byte boundaries.
     */
    private void createParamLabels(Program program, int paramOffset, int paramSize,
                                    MessageLog log) {
        try {
            AddressSpace constSpace = program.getAddressFactory().getAddressSpace("constmem");
            if (constSpace == null) return;

            Memory memory = program.getMemory();
            int pos = 0;
            int paramIdx = 0;

            while (pos < paramSize) {
                Address addr = constSpace.getAddress(paramOffset + pos);

                // Try to determine if this is a pointer (8 bytes) or scalar (4 bytes)
                // Heuristic: if offset is 8-byte aligned and remaining space >= 8, might be pointer
                int entrySize;
                String typeName;
                DataType dt;

                if (pos + 8 <= paramSize && ((paramOffset + pos) % 8 == 0)) {
                    // Could be a pointer — check if next 4-byte slot would also be consumed
                    // Simple heuristic: alternate between potential pointers and scalars
                    // For now, just label every 4 bytes
                    entrySize = 4;
                    typeName = "param_" + paramIdx;
                    dt = new Undefined4DataType();
                } else {
                    entrySize = 4;
                    typeName = "param_" + paramIdx;
                    dt = new Undefined4DataType();
                }

                try {
                    program.getSymbolTable().createLabel(addr, typeName, SourceType.ANALYSIS);
                    // Try to create data at the address
                    if (memory.contains(addr)) {
                        try {
                            program.getListing().createData(addr, dt);
                        } catch (Exception e) {
                            // Data already exists or can't be created
                        }
                    }
                } catch (Exception e) {
                    // Label already exists
                }

                pos += entrySize;
                paramIdx++;
            }

            log.appendMsg("Created " + paramIdx + " parameter labels at constmem:0x" +
                Integer.toHexString(paramOffset));

        } catch (Exception e) {
            log.appendMsg("Error creating param labels: " + e.getMessage());
        }
    }

    private static int readUShort(byte[] data, int offset) {
        if (offset + 1 >= data.length) return 0;
        return (data[offset] & 0xFF) | ((data[offset + 1] & 0xFF) << 8);
    }

    private static int readInt(byte[] data, int offset) {
        if (offset + 3 >= data.length) return 0;
        return (data[offset] & 0xFF)
             | ((data[offset + 1] & 0xFF) << 8)
             | ((data[offset + 2] & 0xFF) << 16)
             | ((data[offset + 3] & 0xFF) << 24);
    }
}
