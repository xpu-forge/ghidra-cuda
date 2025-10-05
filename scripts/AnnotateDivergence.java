// Mark divergence regions (BSSY/BSYNC pairs), predicated branches, and BREAK instructions.
// @category SASS

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;

public class AnnotateDivergence extends GhidraScript {

    @Override
    public void run() throws Exception {
        Listing listing = currentProgram.getListing();
        BookmarkManager bookmarkMgr = currentProgram.getBookmarkManager();

        int bssyCount = 0;
        int bsyncCount = 0;
        int breakCount = 0;
        int divergentBranchCount = 0;
        int currentDepth = 0;
        int maxDepth = 0;

        InstructionIterator iter = listing.getInstructions(true);
        Instruction prevInstr = null;

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            String mnemonic = instr.getMnemonicString();
            String instrStr = instr.toString();

            if (mnemonic == null) {
                prevInstr = instr;
                continue;
            }

            if (mnemonic.equals("BSSY") || mnemonic.startsWith("BSSY.")) {
                bssyCount++;
                currentDepth++;
                if (currentDepth > maxDepth) {
                    maxDepth = currentDepth;
                }

                String comment = "\u25b6 DIVERGENT REGION START \u2014 threads in warp may take different paths. Convergence target set.";
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Divergence", "Divergent region start (depth " + currentDepth + ")");

            } else if (mnemonic.equals("BSYNC") || mnemonic.startsWith("BSYNC.")) {
                bsyncCount++;

                String comment = "\u25c0 RECONVERGENCE POINT \u2014 all warp threads rejoin here";
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Divergence", "Reconvergence point (depth " + currentDepth + ")");

                if (currentDepth > 0) {
                    currentDepth--;
                }

            } else if (mnemonic.equals("BREAK") || mnemonic.startsWith("BREAK.")) {
                breakCount++;

                String comment = "\u26a1 BREAK \u2014 early exit from convergence region";
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Divergence", "Break from convergence region");

            } else if (mnemonic.equals("BRA") || mnemonic.startsWith("BRA.")) {
                // Check if this BRA is predicated
                boolean isPredicated = false;

                // Method 1: check for "@" in the instruction representation (predicate guard)
                if (instrStr.contains("@")) {
                    isPredicated = true;
                }

                // Method 2: check if the previous instruction sets a predicate (ISETP/FSETP)
                if (!isPredicated && prevInstr != null) {
                    String prevMnemonic = prevInstr.getMnemonicString();
                    if (prevMnemonic != null &&
                            (prevMnemonic.contains("ISETP") || prevMnemonic.contains("FSETP") ||
                             prevMnemonic.contains("DSETP") || prevMnemonic.contains("HSETP") ||
                             prevMnemonic.contains("IMNMX") || prevMnemonic.contains("PLOP3"))) {
                        isPredicated = true;
                    }
                }

                if (isPredicated) {
                    divergentBranchCount++;

                    String comment = "DIVERGENT BRANCH \u2014 warp threads may diverge here";
                    listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                    bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                            "Divergence", "Divergent branch");
                }
            }

            prevInstr = instr;
        }

        int regionCount = Math.min(bssyCount, bsyncCount);
        println("Found " + regionCount + " divergence regions (max nesting depth " + maxDepth + ")");
        println("  BSSY: " + bssyCount + ", BSYNC: " + bsyncCount +
                ", BREAK: " + breakCount + ", Divergent branches: " + divergentBranchCount);
    }
}
