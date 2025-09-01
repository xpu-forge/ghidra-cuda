package sass;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.AddressSetView;
import ghidra.program.model.listing.Program;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.util.task.TaskMonitor;

/**
 * Ghidra analyzer for NVIDIA cubin kernel metadata.
 *
 * After the ELF loader creates memory blocks for .nv.info sections,
 * this analyzer parses the kernel attributes (register count, shared
 * memory size, max threads, etc.) and adds them as comments/bookmarks.
 */
public class CubinAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "CUDA Kernel Metadata";
    private static final String DESCRIPTION =
        "Extracts kernel metadata (register count, shared memory size, " +
        "max threads) from .nv.info sections in CUDA binaries.";

    // Common NV info attribute IDs
    private static final int EIATTR_REGCOUNT      = 0x1704;
    private static final int EIATTR_MAX_STACK_SIZE = 0x1903;
    private static final int EIATTR_MAX_THREADS   = 0x1D04;
    private static final int EIATTR_REQNTID       = 0x1004;
    private static final int EIATTR_FRAME_SIZE    = 0x1101;

    public CubinAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.BYTE_ANALYZER);
        setDefaultEnablement(true);
        setPriority(ghidra.app.services.AnalysisPriority.FORMAT_ANALYSIS.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        // Only analyze if this is a CUDA/SASS program
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.contains("SASS") || processorName.contains("CUDA");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {

        Memory memory = program.getMemory();

        for (MemoryBlock block : memory.getBlocks()) {
            String name = block.getName();
            if (name.startsWith(".nv.info")) {
                parseNvInfoBlock(program, block, log);
            }
        }

        return true;
    }

    private void parseNvInfoBlock(Program program, MemoryBlock block, MessageLog log) {
        try {
            Memory memory = program.getMemory();
            long size = block.getSize();
            byte[] data = new byte[(int) size];
            memory.getBytes(block.getStart(), data);

            int pos = 0;
            while (pos < data.length - 8) {
                int attr = readUShort(data, pos);
                int attrSize = readUShort(data, pos + 2);

                if (attrSize <= 0 || pos + 4 + attrSize > data.length) break;

                switch (attr) {
                    case EIATTR_REGCOUNT:
                        if (attrSize >= 4) {
                            int regCount = readInt(data, pos + 4);
                            log.appendMsg(block.getName() + ": Register count = " + regCount);
                        }
                        break;
                    case EIATTR_MAX_STACK_SIZE:
                        if (attrSize >= 4) {
                            int stackSize = readInt(data, pos + 4);
                            log.appendMsg(block.getName() + ": Max stack size = " + stackSize);
                        }
                        break;
                    case EIATTR_MAX_THREADS:
                        if (attrSize >= 4) {
                            int maxThreads = readInt(data, pos + 4);
                            log.appendMsg(block.getName() + ": Max threads = " + maxThreads);
                        }
                        break;
                }

                pos += 4 + attrSize;
                // Align to 4 bytes
                pos = (pos + 3) & ~3;
            }
        } catch (Exception e) {
            log.appendMsg("Error parsing " + block.getName() + ": " + e.getMessage());
        }
    }

    private static int readUShort(byte[] data, int offset) {
        return (data[offset] & 0xFF) | ((data[offset + 1] & 0xFF) << 8);
    }

    private static int readInt(byte[] data, int offset) {
        return (data[offset] & 0xFF)
             | ((data[offset + 1] & 0xFF) << 8)
             | ((data[offset + 2] & 0xFF) << 16)
             | ((data[offset + 3] & 0xFF) << 24);
    }
}
