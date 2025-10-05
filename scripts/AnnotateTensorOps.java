// Annotate tensor core operations (HMMA, IMMA, HFMA2, HADD2) in SASS disassembly.
// Detects matrix multiply-accumulate patterns and marks tensor core tiles.
// @category SASS

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;

import java.util.*;

public class AnnotateTensorOps extends GhidraScript {

    @Override
    public void run() throws Exception {
        Listing listing = currentProgram.getListing();
        BookmarkManager bookmarkMgr = currentProgram.getBookmarkManager();

        int hmmaCount = 0;
        int immaCount = 0;
        int hfma2Count = 0;
        int hadd2Count = 0;

        // First pass: annotate individual tensor core instructions
        InstructionIterator iter = listing.getInstructions(true);
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            String mnemonic = instr.getMnemonicString();
            if (mnemonic == null) continue;

            if (mnemonic.contains("HMMA")) {
                hmmaCount++;
                String comment = getHmmaComment(mnemonic);
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Tensor Core", "HMMA: FP16 matrix multiply-accumulate");

            } else if (mnemonic.contains("IMMA")) {
                immaCount++;
                String comment = "TENSOR CORE (INT): C[INT32] += A[INT8/INT4] * B[INT8/INT4]\n" +
                        "  Integer matrix multiply-accumulate across warp";
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Tensor Core", "IMMA: integer matrix multiply-accumulate");

            } else if (mnemonic.contains("HFMA2")) {
                hfma2Count++;
                String comment = "FP16x2: packed half-precision FMA (2 operations in parallel)";
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Tensor Core", "HFMA2: packed FP16 fused multiply-add");

            } else if (mnemonic.contains("HADD2")) {
                hadd2Count++;
                String comment = "FP16x2: packed half-precision add (2 operations in parallel)";
                listing.setComment(instr.getAddress(), CodeUnit.PRE_COMMENT, comment);
                bookmarkMgr.setBookmark(instr.getAddress(), BookmarkType.NOTE,
                        "Tensor Core", "HADD2: packed FP16 add");
            }
        }

        // Second pass: detect sequences of HMMA instructions (tensor core tiles)
        // Multiple nearby HMMA instructions indicate a matmul tile over the K dimension
        iter = listing.getInstructions(true);
        List<Address> hmmaSequence = new ArrayList<>();
        Address sequenceStart = null;
        int gapCount = 0;
        final int MAX_GAP = 8; // allow up to 8 non-HMMA instructions between HMMAs in a tile

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            String mnemonic = instr.getMnemonicString();
            if (mnemonic == null) {
                gapCount++;
                checkAndAnnotateSequence(listing, bookmarkMgr, hmmaSequence, sequenceStart, gapCount, MAX_GAP);
                if (gapCount > MAX_GAP) {
                    hmmaSequence.clear();
                    sequenceStart = null;
                    gapCount = 0;
                }
                continue;
            }

            if (mnemonic.contains("HMMA")) {
                if (hmmaSequence.isEmpty()) {
                    sequenceStart = instr.getAddress();
                }
                hmmaSequence.add(instr.getAddress());
                gapCount = 0;
            } else {
                gapCount++;
                if (gapCount > MAX_GAP && !hmmaSequence.isEmpty()) {
                    annotateSequence(listing, bookmarkMgr, hmmaSequence, sequenceStart);
                    hmmaSequence.clear();
                    sequenceStart = null;
                    gapCount = 0;
                }
            }
        }

        // Handle trailing sequence at end of instruction stream
        if (!hmmaSequence.isEmpty()) {
            annotateSequence(listing, bookmarkMgr, hmmaSequence, sequenceStart);
        }

        int totalTensor = hmmaCount + immaCount + hfma2Count + hadd2Count;
        println("Found " + totalTensor + " tensor core operations (" +
                hmmaCount + " HMMA, " + immaCount + " IMMA, " +
                hfma2Count + " HFMA2" +
                (hadd2Count > 0 ? ", " + hadd2Count + " HADD2" : "") + ")");
    }

    private String getHmmaComment(String mnemonic) {
        StringBuilder sb = new StringBuilder();
        sb.append("TENSOR CORE: C[FP32] += A[FP16] * B[FP16]\n");
        sb.append("  Matrix fragments distributed across 32 warp threads\n");
        sb.append("  Each thread holds a portion of the A, B, C matrices");

        // Check for specific HMMA shape variants
        if (mnemonic.contains("16816")) {
            sb.append("\n  Shape: 16x8x16 (m16n8k16)");
        } else if (mnemonic.contains("16832")) {
            sb.append("\n  Shape: 16x8x32 (m16n8k32)");
        } else if (mnemonic.contains("1688")) {
            sb.append("\n  Shape: 16x8x8 (m16n8k8)");
        } else if (mnemonic.contains("16816")) {
            sb.append("\n  Shape: 16x8x16");
        }

        return sb.toString();
    }

    private void checkAndAnnotateSequence(Listing listing, BookmarkManager bookmarkMgr,
                                          List<Address> sequence, Address start,
                                          int gapCount, int maxGap) {
        // This is called during gap processing; actual annotation happens in annotateSequence
    }

    private void annotateSequence(Listing listing, BookmarkManager bookmarkMgr,
                                  List<Address> hmmaAddresses, Address sequenceStart) {
        if (hmmaAddresses.size() < 2 || sequenceStart == null) {
            return;
        }

        // Annotate the start of the sequence
        String existing = listing.getComment(CodeUnit.PRE_COMMENT, sequenceStart);
        String tileNote = "TENSOR CORE LOOP: accumulating matrix product over K dimension\n" +
                "  TENSOR TILE: " + hmmaAddresses.size() + " HMMA instructions in this tile";

        if (existing != null) {
            listing.setComment(sequenceStart, CodeUnit.PRE_COMMENT,
                    existing + "\n" + tileNote);
        } else {
            listing.setComment(sequenceStart, CodeUnit.PRE_COMMENT, tileNote);
        }

        bookmarkMgr.setBookmark(sequenceStart, BookmarkType.NOTE,
                "Tensor Core", "Tensor tile: " + hmmaAddresses.size() + " HMMA ops");
    }
}
