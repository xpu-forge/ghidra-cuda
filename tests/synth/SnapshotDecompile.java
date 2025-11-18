// Decompile every function in the loaded program and write a normalized
// representation to the path passed as the first script argument.
//
// "Normalized" means we drop or canonicalize anything that varies run-to-run
// without reflecting a real decompilation change:
//   - decompile timestamps / Ghidra version banners
//   - per-function entry-point addresses (printed as "@ <addr>" only as a
//     stable marker, not part of the diff payload)
//   - default variable names like uVar1, iVar1 that change as the analyzer's
//     register coloring shifts (we keep them — they signal real differences)
//
// The output format is one block per function:
//
//   // === <name> ===
//   <C body produced by Ghidra's decompiler>
//
// Snapshots are byte-compared by the pytest harness. To accept a change as
// expected, run with SNAPSHOT_UPDATE=1 and the harness will overwrite the
// committed snapshot.

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.decompiler.DecompiledFunction;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class SnapshotDecompile extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            println("SnapshotDecompile: usage -postScript SnapshotDecompile.java <out_path>");
            return;
        }
        String outPath = args[0];

        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);

        // Collect functions and sort by entry-point address so the output
        // ordering is deterministic regardless of analyzer iteration order.
        List<Function> functions = new ArrayList<>();
        FunctionIterator iter = currentProgram.getListing().getFunctions(true);
        while (iter.hasNext()) {
            functions.add(iter.next());
        }
        Collections.sort(functions,
            (a, b) -> a.getEntryPoint().compareTo(b.getEntryPoint()));

        try (PrintWriter pw = new PrintWriter(new FileWriter(outPath))) {
            pw.println("// program: " + currentProgram.getName());
            pw.println("// language: " + currentProgram.getLanguageID());
            pw.println("// functions: " + functions.size());
            pw.println();

            for (Function func : functions) {
                pw.println("// === " + func.getName() + " ===");
                DecompileResults results = decomp.decompileFunction(func, 30, monitor);
                if (results.decompileCompleted()) {
                    DecompiledFunction df = results.getDecompiledFunction();
                    if (df != null && df.getC() != null) {
                        pw.println(normalize(df.getC()));
                    } else {
                        pw.println("// (no C output)");
                    }
                } else {
                    pw.println("// DECOMPILE FAILED: " + results.getErrorMessage());
                }
                pw.println();
            }
        } finally {
            decomp.dispose();
        }
        println("SnapshotDecompile: wrote " + functions.size() + " functions to " + outPath);
    }

    /**
     * Strip volatile fragments (timestamps, absolute addresses in WARNING
     * banners, etc.) so the snapshot is stable under noise that doesn't
     * indicate a decompilation change.
     */
    private static String normalize(String c) {
        // Some Ghidra builds emit a `WARNING: address ...` banner that varies
        // depending on memory layout. Strip the address tail.
        c = c.replaceAll(
            "(?m)^WARNING: .*at\\s+\\w+\\s*$",
            "WARNING: <address-stripped>");
        // Trailing whitespace per line
        c = c.replaceAll("(?m)\\s+$", "");
        return c;
    }
}
