package sass;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.data.*;
import ghidra.util.task.TaskMonitor;

import java.util.*;
import java.util.regex.*;

/**
 * Ghidra analyzer for NVIDIA CUDA kernel analysis.
 *
 * Runs automatically after disassembly to provide:
 * 1. Kernel parameter labeling from .nv.info sections
 * 2. Parameter type inference (pointer/int/float/double)
 * 3. Divergence region annotation (BSSY/BSYNC pairs)
 * 4. Warp shuffle annotation and reduction detection
 * 5. Memory access pattern classification
 * 6. Tensor core operation annotation
 */
public class CubinAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "CUDA GPU Analysis";
    private static final String DESCRIPTION =
        "Comprehensive CUDA kernel analysis: parameter labeling and type " +
        "inference, divergence regions, warp shuffles, memory patterns, " +
        "and tensor core annotations.";

    private static final int EIATTR_PARAM_CBANK = 0x0a;
    private static final int EIATTR_KPARAM_INFO = 0x17;
    private static final int FMT_FLAG = 0x01;
    private static final int FMT_SHORT = 0x03;
    private static final int FMT_DATA = 0x04;

    public CubinAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.INSTRUCTION_ANALYZER);
        setDefaultEnablement(true);
        setPriority(ghidra.app.services.AnalysisPriority.DATA_ANALYSIS.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.contains("SASS") || processorName.contains("CUDA") ||
               processorName.contains("NVIDIA");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {

        // Phase 1: Parse .nv.info for parameter layout
        parseNvInfoSections(program, log);

        // Phase 2: Annotate instructions
        annotateInstructions(program, monitor, log);

        return true;
    }

    // ═══════════════════════════════════════════════════════════════════════
    // Phase 1: Parameter labeling from .nv.info
    // ═══════════════════════════════════════════════════════════════════════

    private void parseNvInfoSections(Program program, MessageLog log) {
        Memory memory = program.getMemory();
        for (MemoryBlock block : memory.getBlocks()) {
            String name = block.getName();
            if (name.startsWith(".nv.info.") || name.startsWith(".nv.info._")) {
                parseKernelNvInfo(program, block, log);
            }
        }
    }

    private void parseKernelNvInfo(Program program, MemoryBlock block, MessageLog log) {
        try {
            Memory memory = program.getMemory();
            byte[] data = new byte[(int) block.getSize()];
            memory.getBytes(block.getStart(), data);

            int paramOffset = -1;
            int paramSize = -1;

            int pos = 0;
            while (pos < data.length - 4) {
                int fmt = data[pos] & 0xFF;
                int attrId = data[pos + 1] & 0xFF;
                int val = readUShort(data, pos + 2);

                int entrySize;
                if (fmt == FMT_DATA) entrySize = 4 + val;
                else if (fmt == FMT_SHORT || fmt == FMT_FLAG) entrySize = 4;
                else break;

                if (pos + entrySize > data.length) break;

                if (attrId == EIATTR_PARAM_CBANK && fmt == FMT_DATA && val >= 8) {
                    paramOffset = readUShort(data, pos + 8);
                    paramSize = readUShort(data, pos + 10);
                }

                pos += entrySize;
                pos = (pos + 3) & ~3;
            }

            if (paramOffset >= 0 && paramSize > 0) {
                createParamLabels(program, paramOffset, paramSize, log);
            }
        } catch (Exception e) {
            log.appendMsg("Error parsing " + block.getName() + ": " + e.getMessage());
        }
    }

    private void createParamLabels(Program program, int paramOffset, int paramSize,
                                    MessageLog log) {
        try {
            AddressSpace constSpace = program.getAddressFactory().getAddressSpace("constmem");
            if (constSpace == null) return;

            int pos = 0;
            int paramIdx = 0;
            while (pos < paramSize) {
                Address addr = constSpace.getAddress(paramOffset + pos);
                String typeName = "param_" + paramIdx;
                try {
                    program.getSymbolTable().createLabel(addr, typeName, SourceType.ANALYSIS);
                    if (program.getMemory().contains(addr)) {
                        try { program.getListing().createData(addr, new Undefined4DataType()); }
                        catch (Exception e) { /* already exists */ }
                    }
                } catch (Exception e) { /* label exists */ }
                pos += 4;
                paramIdx++;
            }
            log.appendMsg("Created " + paramIdx + " parameter labels at constmem:0x" +
                Integer.toHexString(paramOffset));
        } catch (Exception e) {
            log.appendMsg("Error creating param labels: " + e.getMessage());
        }
    }

    // ═══════════════════════════════════════════════════════════════════════
    // Phase 2: Instruction annotation (single pass)
    // ═══════════════════════════════════════════════════════════════════════

    private void annotateInstructions(Program program, TaskMonitor monitor, MessageLog log) {
        Listing listing = program.getListing();
        BookmarkManager bookmarkMgr = program.getBookmarkManager();
        InstructionIterator iter = listing.getInstructions(true);

        int divergenceRegions = 0, shuffles = 0, reductions = 0;
        int globalMem = 0, sharedMem = 0, localMem = 0;
        int tensorOps = 0;

        // Shuffle reduction tracking
        int consecutiveShfl = 0;
        int shflGap = 0;
        Address reductionStart = null;

        // Param type inference tracking
        Map<String, Set<String>> paramMnemonics = new LinkedHashMap<>();
        Pattern cbufPattern = Pattern.compile("c\\[0x0\\]\\[0x([0-9a-f]+)\\]");

        // Collect param addresses for type inference
        AddressSpace constSpace = program.getAddressFactory().getAddressSpace("constmem");
        Map<Long, String> paramAddresses = new HashMap<>();
        if (constSpace != null) {
            for (ghidra.program.model.symbol.Symbol sym :
                    program.getSymbolTable().getSymbolIterator()) {
                if (sym.getName().startsWith("param_") &&
                    sym.getAddress().getAddressSpace().equals(constSpace)) {
                    paramAddresses.put(sym.getAddress().getOffset(), sym.getName());
                    paramMnemonics.put(sym.getName(), new LinkedHashSet<>());
                }
            }
        }

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;
            Instruction instr = iter.next();
            String mnemonic = instr.getMnemonicString();
            if (mnemonic == null) continue;

            Address addr = instr.getAddress();
            String repr = instr.toString();

            // ─── Divergence ───
            if (mnemonic.equals("BSSY")) {
                setComment(listing, addr,
                    ">> DIVERGENT REGION START — warp threads may take different paths");
                bookmarkMgr.setBookmark(addr, BookmarkType.NOTE, "GPU", "Divergence region start");
                divergenceRegions++;
            } else if (mnemonic.equals("BSYNC")) {
                setComment(listing, addr,
                    "<< RECONVERGENCE POINT — all warp threads rejoin");
                bookmarkMgr.setBookmark(addr, BookmarkType.NOTE, "GPU", "Reconvergence");
            } else if (mnemonic.equals("BREAK")) {
                setComment(listing, addr, "BREAK — early exit from convergence region");
            }

            // ─── Warp Shuffles ───
            if (mnemonic.equals("SHFL") || mnemonic.startsWith("SHFL.")) {
                shuffles++;
                String shflType = "WARP SHUFFLE";
                if (mnemonic.contains("DOWN")) shflType += " DOWN: lane N receives from lane N+delta";
                else if (mnemonic.contains("UP")) shflType += " UP: lane N receives from lane N-delta";
                else if (mnemonic.contains("IDX")) shflType += " INDEX: lane N receives from lane idx";
                else if (mnemonic.contains("BFLY")) shflType += " BUTTERFLY: lane N exchanges with lane N^delta";
                else shflType += ": inter-lane data exchange";
                setComment(listing, addr, shflType);
                bookmarkMgr.setBookmark(addr, BookmarkType.NOTE, "GPU", "Warp Shuffle");

                // Reduction pattern tracking
                if (consecutiveShfl == 0) reductionStart = addr;
                consecutiveShfl++;
                shflGap = 0;
            } else if ((mnemonic.contains("FADD") || mnemonic.contains("HADD") ||
                        mnemonic.contains("DADD")) && consecutiveShfl > 0) {
                shflGap = 0; // Add between shuffles is part of pattern
            } else if (consecutiveShfl > 0) {
                shflGap++;
                if (shflGap > 3) {
                    if (consecutiveShfl >= 2 && reductionStart != null) {
                        reductions++;
                        String note = "WARP REDUCTION: sum across " + consecutiveShfl +
                            " shuffle steps (" + (1 << consecutiveShfl) + " lanes)";
                        appendComment(listing, reductionStart, note);
                        bookmarkMgr.setBookmark(reductionStart, BookmarkType.NOTE,
                            "GPU", "Warp Reduction");
                    }
                    consecutiveShfl = 0;
                    reductionStart = null;
                    shflGap = 0;
                }
            }

            // ─── Memory Patterns ───
            if (mnemonic.startsWith("LDG") || mnemonic.startsWith("STG") ||
                mnemonic.equals("LD") || mnemonic.equals("ST")) {
                globalMem++;
            } else if (mnemonic.startsWith("LDS") || mnemonic.startsWith("STS")) {
                sharedMem++;
                setComment(listing, addr, "SHARED MEMORY: per-block scratchpad");
            } else if (mnemonic.startsWith("LDL") || mnemonic.startsWith("STL")) {
                localMem++;
                setComment(listing, addr, "LOCAL MEMORY: thread-private spill");
            }

            // ─── Tensor Core ───
            if (mnemonic.startsWith("HMMA")) {
                tensorOps++;
                setComment(listing, addr,
                    "TENSOR CORE: C[FP32] += A[FP16] * B[FP16]\n" +
                    "  Matrix fragments distributed across 32 warp threads");
                bookmarkMgr.setBookmark(addr, BookmarkType.NOTE, "GPU", "Tensor Core");
            } else if (mnemonic.startsWith("IMMA")) {
                tensorOps++;
                setComment(listing, addr,
                    "TENSOR CORE (INT): C[INT32] += A[INT8] * B[INT8]");
                bookmarkMgr.setBookmark(addr, BookmarkType.NOTE, "GPU", "Tensor Core");
            } else if (mnemonic.startsWith("HFMA2")) {
                setComment(listing, addr, "FP16x2: packed half-precision FMA (2 ops in parallel)");
            } else if (mnemonic.startsWith("HADD2")) {
                setComment(listing, addr, "FP16x2: packed half-precision add (2 ops in parallel)");
            }

            // ─── Barrier ───
            if (mnemonic.startsWith("BAR")) {
                setComment(listing, addr, "__syncthreads() — block-level barrier");
            }

            // ─── Parameter type inference: track which instructions reference params ───
            // Check cbuf references: c[0x0][offset]
            Matcher cbufMatch = cbufPattern.matcher(repr);
            while (cbufMatch.find()) {
                try {
                    long rawOffset = Long.parseLong(cbufMatch.group(1), 16);
                    long byteOffset = rawOffset * 4;
                    String paramName = paramAddresses.get(byteOffset);
                    if (paramName != null) {
                        paramMnemonics.get(paramName).add(mnemonic);
                    }
                } catch (Exception e) { /* ignore */ }
            }
            // Check text references
            for (Map.Entry<Long, String> entry : paramAddresses.entrySet()) {
                if (repr.contains(entry.getValue())) {
                    paramMnemonics.get(entry.getValue()).add(mnemonic);
                }
            }
        }

        // Trailing reduction check
        if (consecutiveShfl >= 2 && reductionStart != null) {
            reductions++;
            appendComment(listing, reductionStart,
                "WARP REDUCTION: sum across " + consecutiveShfl + " shuffle steps");
        }

        // ─── Apply parameter type inference ───
        applyParamTypes(program, paramMnemonics, log);

        // ─── Log summary ───
        log.appendMsg("GPU Analysis: " + divergenceRegions + " divergence regions, " +
            shuffles + " shuffles (" + reductions + " reductions), " +
            globalMem + " global / " + sharedMem + " shared / " + localMem + " local mem, " +
            tensorOps + " tensor ops");
    }

    // ═══════════════════════════════════════════════════════════════════════
    // Parameter type inference
    // ═══════════════════════════════════════════════════════════════════════

    private void applyParamTypes(Program program, Map<String, Set<String>> paramMnemonics,
                                  MessageLog log) {
        Listing listing = program.getListing();
        AddressSpace constSpace = program.getAddressFactory().getAddressSpace("constmem");
        if (constSpace == null) return;

        int pointers = 0, ints = 0, floats = 0;

        for (Map.Entry<String, Set<String>> entry : paramMnemonics.entrySet()) {
            String paramName = entry.getKey();
            Set<String> mnemonics = entry.getValue();
            if (mnemonics.isEmpty()) continue;

            String type = null;
            String reason = null;

            // Priority: ISETP (int) > FSETP/FFMA (float) > DFMA (double) > LDG (pointer) > IMAD.WIDE (pointer)
            for (String m : mnemonics) {
                if (m.contains("ISETP") || m.contains("UISETP")) {
                    type = "int"; reason = "bounds check"; break;
                }
            }
            if (type == null) for (String m : mnemonics) {
                if (m.startsWith("FFMA") || m.startsWith("FMUL") || m.startsWith("FADD") ||
                    m.startsWith("FSETP")) {
                    type = "float"; reason = "FP arithmetic"; break;
                }
            }
            if (type == null) for (String m : mnemonics) {
                if (m.startsWith("DFMA") || m.startsWith("DMUL") || m.startsWith("DADD")) {
                    type = "double"; reason = "FP64 arithmetic"; break;
                }
            }
            if (type == null) for (String m : mnemonics) {
                if (m.startsWith("LDG") || m.startsWith("STG")) {
                    type = "pointer"; reason = "memory address"; break;
                }
            }
            if (type == null) for (String m : mnemonics) {
                if (m.contains("IMAD") && m.contains("WIDE")) {
                    type = "pointer"; reason = "indexed access base"; break;
                }
            }

            if (type != null) {
                // Find the param address and set comment
                int paramIdx = Integer.parseInt(paramName.replace("param_", ""));
                try {
                    // Find the symbol
                    for (ghidra.program.model.symbol.Symbol sym :
                            program.getSymbolTable().getSymbolIterator()) {
                        if (sym.getName().equals(paramName) &&
                            sym.getAddress().getAddressSpace().equals(constSpace)) {
                            setComment(listing, sym.getAddress(),
                                "PARAM TYPE: " + type + " (" + reason + ")");
                            break;
                        }
                    }
                } catch (Exception e) { /* ignore */ }

                if ("pointer".equals(type)) pointers++;
                else if ("int".equals(type)) ints++;
                else if ("float".equals(type)) floats++;
            }
        }

        if (pointers + ints + floats > 0) {
            log.appendMsg("Parameter types: " + pointers + " pointers, " +
                ints + " int, " + floats + " float");
        }
    }

    // ═══════════════════════════════════════════════════════════════════════
    // Helpers
    // ═══════════════════════════════════════════════════════════════════════

    @SuppressWarnings("deprecation")
    private void setComment(Listing listing, Address addr, String comment) {
        listing.setComment(addr, CodeUnit.PRE_COMMENT, comment);
    }

    @SuppressWarnings("deprecation")
    private void appendComment(Listing listing, Address addr, String comment) {
        String existing = listing.getComment(CodeUnit.PRE_COMMENT, addr);
        if (existing != null) {
            listing.setComment(addr, CodeUnit.PRE_COMMENT, existing + "\n" + comment);
        } else {
            listing.setComment(addr, CodeUnit.PRE_COMMENT, comment);
        }
    }

    private static int readUShort(byte[] data, int offset) {
        if (offset + 1 >= data.length) return 0;
        return (data[offset] & 0xFF) | ((data[offset + 1] & 0xFF) << 8);
    }
}
