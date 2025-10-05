// Annotate warp shuffle instructions and detect reduction patterns in SASS disassembly.
// @category SASS

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;

public class AnnotateShuffles extends GhidraScript {

    @Override
    public void run() throws Exception {
        Listing listing = currentProgram.getListing();
        BookmarkManager bookmarkMgr = currentProgram.getBookmarkManager();

        int shuffleCount = 0;
        int reductionCount = 0;

        // First pass: annotate individual shuffle instructions
        InstructionIterator iter = listing.getInstructions(true);
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            String mnemonic = instr.getMnemonicString();

            if (mnemonic == null || !mnemonic.contains("SHFL")) {
                continue;
            }

            shuffleCount++;
            String comment = getShuffleComment(mnemonic);

            listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
            bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                    "Warp Shuffle", comment);
        }

        // Second pass: detect reduction patterns
        // A reduction pattern is multiple SHFL.DOWN with FADD between them
        // Allow up to 3 non-pattern instructions as gap (LOP3, etc.)
        iter = listing.getInstructions(true);
        int consecutiveShflDown = 0;
        int gapCount = 0;
        Address reductionStart = null;

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            String mnemonic = instr.getMnemonicString();
            if (mnemonic == null) continue;

            // Match SHFL (opcode 0xF89 = SHFL.DOWN in nvdisasm, but mnemonic is just "SHFL")
            boolean isShflDown = mnemonic.equals("SHFL") ||
                (mnemonic.contains("SHFL") && mnemonic.contains("DOWN"));
            boolean isAdd = mnemonic.contains("FADD") || mnemonic.contains("HADD") ||
                            mnemonic.contains("DADD");

            if (isShflDown) {
                if (consecutiveShflDown == 0) {
                    reductionStart = instr.getAddress();
                }
                consecutiveShflDown++;
                gapCount = 0;
            } else if (isAdd && consecutiveShflDown > 0) {
                gapCount = 0; // Add between shuffles is part of pattern
            } else if (consecutiveShflDown > 0) {
                gapCount++;
                if (gapCount > 3) {
                    // End of pattern — emit if we found enough shuffles
                    if (consecutiveShflDown >= 2) {
                        reductionCount++;
                        String note = "WARP REDUCTION PATTERN: sum across " +
                            consecutiveShflDown + " shuffle steps (" +
                            (1 << consecutiveShflDown) + " lanes)";
                        String existing = listing.getComment(CodeUnit.PRE_COMMENT, reductionStart);
                        if (existing != null) {
                            listing.setComment(reductionStart, CodeUnit.PRE_COMMENT,
                                    existing + "\n" + note);
                        } else {
                            listing.setComment(reductionStart, CodeUnit.PRE_COMMENT, note);
                        }
                        bookmarkMgr.setBookmark(reductionStart, BookmarkType.NOTE,
                                "Warp Shuffle", note);
                    }
                    consecutiveShflDown = 0;
                    reductionStart = null;
                    gapCount = 0;
                }
            }
        }

        // Check trailing reduction at end of instruction stream
        if (consecutiveShflDown >= 2 && reductionStart != null) {
            reductionCount++;
            String existing = listing.getComment(CodeUnit.PRE_COMMENT, reductionStart);
            String reductionNote = "WARP REDUCTION PATTERN: sum across warp lanes";
            if (existing != null) {
                listing.setComment(reductionStart, CodeUnit.PRE_COMMENT,
                        existing + "\n" + reductionNote);
            } else {
                listing.setComment(reductionStart, CodeUnit.PRE_COMMENT, reductionNote);
            }
            bookmarkMgr.setBookmark(reductionStart, BookmarkType.NOTE,
                    "Warp Shuffle", reductionNote);
        }

        println("Found " + shuffleCount + " shuffle instructions (" +
                reductionCount + " reduction patterns)");
    }

    private String getShuffleComment(String mnemonic) {
        if (mnemonic.contains("SHFL.DOWN")) {
            return "WARP SHUFFLE DOWN: lane N receives value from lane N+delta";
        } else if (mnemonic.contains("SHFL.UP")) {
            return "WARP SHUFFLE UP: lane N receives value from lane N-delta";
        } else if (mnemonic.contains("SHFL.IDX")) {
            return "WARP SHUFFLE INDEX: lane N receives value from lane idx";
        } else if (mnemonic.contains("SHFL.BFLY")) {
            return "WARP SHUFFLE BUTTERFLY: lane N exchanges with lane N^delta";
        } else {
            return "WARP SHUFFLE: inter-lane data exchange";
        }
    }
}
