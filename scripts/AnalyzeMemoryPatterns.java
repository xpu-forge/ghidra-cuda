// Classify memory access patterns (coalesced, strided, shared, local) in SASS disassembly.
// @category SASS

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.lang.Register;

import java.util.*;

public class AnalyzeMemoryPatterns extends GhidraScript {

    private static final int LOOKBACK = 5;

    @Override
    public void run() throws Exception {
        Listing listing = currentProgram.getListing();
        BookmarkManager bookmarkMgr = currentProgram.getBookmarkManager();

        int globalCount = 0;
        int coalescedCount = 0;
        int sharedCount = 0;
        int localCount = 0;

        // Collect all instructions into a list for lookback capability
        List<Instruction> instructions = new ArrayList<>();
        InstructionIterator iter = listing.getInstructions(true);
        while (iter.hasNext()) {
            instructions.add(iter.next());
        }

        for (int i = 0; i < instructions.size(); i++) {
            if (monitor.isCancelled()) break;

            Instruction instr = instructions.get(i);
            String mnemonic = instr.getMnemonicString();
            if (mnemonic == null) continue;

            boolean isGlobal = mnemonic.startsWith("LDG") || mnemonic.startsWith("STG");
            boolean isShared = mnemonic.startsWith("LDS") || mnemonic.startsWith("STS");
            boolean isLocal  = mnemonic.startsWith("LDL") || mnemonic.startsWith("STL");

            if (!isGlobal && !isShared && !isLocal) continue;

            Address addr = instr.getAddress();
            String comment = null;

            if (isShared) {
                sharedCount++;
                comment = "SHARED MEMORY ACCESS";
                listing.setComment(addr, CodeUnit.PRE_COMMENT, comment);

            } else if (isLocal) {
                localCount++;
                comment = "LOCAL MEMORY (thread-private spill)";
                listing.setComment(addr, CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(addr, BookmarkType.NOTE,
                        "Memory Pattern", "Local memory spill");

            } else if (isGlobal) {
                globalCount++;

                // Look backwards to find IMAD.WIDE that computes the address
                Set<String> sourceRegs = getSourceRegisterNames(instr);
                ImadInfo imadInfo = findImadWide(instructions, i, sourceRegs);

                if (imadInfo != null) {
                    if (imadInfo.stride == 4) {
                        coalescedCount++;
                        comment = "COALESCED ACCESS: threads access consecutive 4-byte elements";
                    } else if (imadInfo.stride == 8) {
                        coalescedCount++;
                        comment = "COALESCED ACCESS: threads access consecutive 8-byte elements";
                    } else {
                        comment = "STRIDED ACCESS (stride=" + imadInfo.stride +
                                "): potential performance issue";
                        bookmarkMgr.setBookmark(addr, BookmarkType.NOTE,
                                "Memory Pattern",
                                "Non-coalesced global access (stride=" + imadInfo.stride + ")");
                    }
                } else {
                    comment = "GLOBAL MEMORY ACCESS";
                    // No IMAD.WIDE found; we cannot determine coalescing
                    bookmarkMgr.setBookmark(addr, BookmarkType.NOTE,
                            "Memory Pattern", "Global access — coalescing unknown");
                }

                listing.setComment(addr, CodeUnit.PRE_COMMENT, comment);
            }
        }

        println("Memory accesses: " + globalCount + " global (" + coalescedCount +
                " coalesced), " + sharedCount + " shared, " + localCount + " local");
    }

    /**
     * Get the names of source (input) registers for an instruction.
     */
    private Set<String> getSourceRegisterNames(Instruction instr) {
        Set<String> regs = new HashSet<>();
        int numOps = instr.getNumOperands();
        // For load instructions, operand 0 is typically dest, rest are sources.
        // For store instructions, operand 0 is typically the value, and the address is in
        // other operands. We collect all register references to be safe.
        for (int op = 0; op < numOps; op++) {
            Object[] opObjects = instr.getOpObjects(op);
            for (Object obj : opObjects) {
                if (obj instanceof Register) {
                    regs.add(((Register) obj).getName());
                }
            }
        }
        return regs;
    }

    /**
     * Get the names of destination (output) registers for an instruction.
     * Convention: operand 0 is typically the destination for SASS.
     */
    private Set<String> getDestRegisterNames(Instruction instr) {
        Set<String> regs = new HashSet<>();
        if (instr.getNumOperands() > 0) {
            Object[] opObjects = instr.getOpObjects(0);
            for (Object obj : opObjects) {
                if (obj instanceof Register) {
                    regs.add(((Register) obj).getName());
                }
            }
        }
        return regs;
    }

    /**
     * Look backwards up to LOOKBACK instructions from index to find an IMAD.WIDE
     * whose destination register overlaps with the given source registers.
     */
    private ImadInfo findImadWide(List<Instruction> instructions, int currentIdx,
                                   Set<String> sourceRegs) {
        int start = Math.max(0, currentIdx - LOOKBACK);
        for (int j = currentIdx - 1; j >= start; j--) {
            Instruction prev = instructions.get(j);
            String prevMnemonic = prev.getMnemonicString();
            if (prevMnemonic == null) continue;

            if (prevMnemonic.contains("IMAD") && prevMnemonic.contains("WIDE")) {
                // Check if any dest register of IMAD.WIDE is a source of the memory op
                Set<String> destRegs = getDestRegisterNames(prev);
                for (String dest : destRegs) {
                    if (sourceRegs.contains(dest)) {
                        // Try to extract stride from the IMAD.WIDE immediate operands
                        int stride = extractStride(prev);
                        return new ImadInfo(prev.getAddress(), stride);
                    }
                }
            }
        }
        return null;
    }

    /**
     * Try to extract the stride (scale factor) from an IMAD.WIDE instruction.
     * IMAD.WIDE computes Rd = Ra * Rb + Rc; the stride is typically Rb as an immediate.
     */
    private int extractStride(Instruction imad) {
        int numOps = imad.getNumOperands();
        // Look through operands for scalar/immediate values that could be the stride
        for (int op = 0; op < numOps; op++) {
            Object[] opObjects = imad.getOpObjects(op);
            for (Object obj : opObjects) {
                if (obj instanceof ghidra.program.model.scalar.Scalar) {
                    long val = ((ghidra.program.model.scalar.Scalar) obj).getValue();
                    // Common strides: 1, 2, 4, 8, 16, etc.
                    if (val > 0 && val <= 1024) {
                        return (int) val;
                    }
                }
            }
        }
        // Also check the instruction text as a fallback
        String text = imad.toString();
        // Try to find immediate like "0x4" or "0x8"
        if (text.contains("0x4") || text.contains(", 4,") || text.contains(", 4 ")) return 4;
        if (text.contains("0x8") || text.contains(", 8,") || text.contains(", 8 ")) return 8;

        // Default: if IMAD.WIDE is present but stride unknown, assume element-sized
        return 4;
    }

    private static class ImadInfo {
        final Address address;
        final int stride;

        ImadInfo(Address address, int stride) {
            this.address = address;
            this.stride = stride;
        }
    }
}
