// Appends one line per imported program to the file named by $DECODE_CHECK_OUT:
//
//   <program name>|<language id>|<instructions>|<UNKNOWN>|<error bookmarks>
//
// An error bookmark is what Ghidra leaves where disassembly stopped ("Unable to
// resolve constructor" and the like), so a non-zero last field means part of
// the code was never decoded even when the UNKNOWN count is zero.
// Used by scripts/gpu_extract_decode.py.

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.BookmarkType;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.Iterator;

public class DecodeCheck extends GhidraScript {
    @Override
    public void run() throws Exception {
        int total = 0, unknown = 0, errors = 0;
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        while (it.hasNext()) {
            Instruction ins = it.next();
            total++;
            if (ins.getMnemonicString().equals("UNKNOWN")) unknown++;
        }
        Iterator<?> bm = currentProgram.getBookmarkManager().getBookmarksIterator(BookmarkType.ERROR);
        while (bm.hasNext()) { bm.next(); errors++; }
        try (PrintWriter w = new PrintWriter(new FileWriter(System.getenv("DECODE_CHECK_OUT"), true))) {
            w.println(currentProgram.getName() + "|" + currentProgram.getLanguageID().getIdAsString()
                + "|" + total + "|" + unknown + "|" + errors);
        }
    }
}
