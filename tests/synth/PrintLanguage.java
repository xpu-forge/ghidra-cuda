// Writes the imported program's language ID to the file given as the first
// script argument. Used by tests/test_loader_arch.py to see which grammar the
// loader chose for a cubin or fatbin.
//
// Usage: -postScript PrintLanguage.java <out-path>

import ghidra.app.script.GhidraScript;

import java.io.FileWriter;
import java.io.PrintWriter;

public class PrintLanguage extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        try (PrintWriter w = new PrintWriter(new FileWriter(args[0]))) {
            w.println(currentProgram.getLanguageID().getIdAsString());
        }
    }
}
