// Verifier script run under Ghidra's analyzeHeadless against a synth cubin.
//
// For every constructor in the manifest produced by generate_synth_cubin.py
// this script checks four things at the canonical-bytes address:
//
//   1. Mnemonic prefix matches the constructor's static prefix.
//   2. Disassembly text carries the expected number of register tokens (RZ
//      count) — catches "operand rendering broken" silently passing as 0
//      operands.
//   3. P-code is non-empty when the constructor body declares assignment /
//      pcodeop call (under PT predicate, build pred_exec adds nothing, so a
//      semantic body is the only contributor).
//   4. For ~25 well-known opcodes (MOV/IADD3/FADD/LDG/STG/...) at least one
//      p-code op of the expected family appears in the dump (INT_ADD,
//      FLOAT_ADD, LOAD, STORE, ...).
//
// Usage:
//   -postScript VerifySynthCubin.java <manifest.json> <result.json>
//
// Result file is JSON: { total, passed, failed, failures: [...] }.

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressFactory;
import ghidra.program.model.lang.OperandType;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.pcode.PcodeOp;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

public class VerifySynthCubin extends GhidraScript {

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) {
            println("VerifySynthCubin: usage -postScript VerifySynthCubin.java "
                + "<manifest_path> <result_path>");
            return;
        }
        String manifestPath = args[0];
        String resultPath = args[1];

        String manifest = new String(Files.readAllBytes(Paths.get(manifestPath)));

        List<Entry> entries = parseManifest(manifest);

        Listing listing = currentProgram.getListing();
        AddressFactory factory = currentProgram.getAddressFactory();
        Address base = factory.getDefaultAddressSpace().getAddress(0);

        // Auto-analysis stops at control-flow instructions (EXIT/RET/BRA),
        // leaving later slots un-disassembled. Force disassembly at every
        // expected address so every constructor gets exercised. Some
        // constructors trip a Sleigh-internal `Scalar.<init>` bit-length
        // crash when they render an `imm32` / `mem_offset` operand
        // directly (the cbuf_off sub-table in sass_base.sinc works around
        // it for cbuf fields; imm32 / mem_offset are not yet wrapped) —
        // catch the exception per-address so one bad constructor doesn't
        // sink the whole run.
        for (Entry e : entries) {
            Address addr = base.add(e.address);
            if (listing.getInstructionAt(addr) == null) {
                try {
                    disassemble(addr);
                } catch (Throwable t) {
                    // Swallow — the slot stays un-disassembled and the
                    // per-entry loop below records a no-instruction
                    // failure for it.
                }
            }
        }

        int total = entries.size();
        int passed = 0;
        List<String> failures = new ArrayList<>();

        for (Entry e : entries) {
            Address addr = base.add(e.address);
            Instruction instr = null;
            try {
                instr = listing.getInstructionAt(addr);
            } catch (Throwable t) {
                failures.add(failureLine(e, "lookup-error", t.getClass().getSimpleName()));
                continue;
            }

            if (instr == null) {
                failures.add(failureLine(e, "no-instruction", "(addr never disassembled)"));
                continue;
            }

            String mnemonic;
            String full;
            try {
                mnemonic = instr.getMnemonicString();
                full = instr.toString();
            } catch (Throwable t) {
                // Rendering crash (Scalar.<init> bit length). Treat as
                // a renderable Sleigh limitation — record the failure
                // class but don't kill the rest of the run.
                failures.add(failureLine(e, "render-crash", t.getClass().getSimpleName() + ": " + t.getMessage()));
                continue;
            }

            // (1) mnemonic prefix
            if (!mnemonic.startsWith(e.expected)) {
                failures.add(failureLine(e, "mnemonic", "got=" + mnemonic));
                continue;
            }

            // (2) operand-token count — RZ for register fields, PT for pred fields.
            // Synth uses 0xFF/0x7 fillers for those, which Ghidra renders as RZ/PT.
            int rzCount = countOccurrences(full, "RZ");
            // A 0xFF filler where a register pair is required (ATOM.CAS on
            // sm_5x/6x) is no valid register: nvdisasm prints it as ???255.
            rzCount += countOccurrences(full, "???255");
            // addr64 sub-table can render as either "RZ.64" or "RZ_64" depending
            // on attach/print semantics. Either form contains "RZ".
            if (rzCount < e.regCount) {
                failures.add(failureLine(e, "operand-count",
                    "expected>=" + e.regCount + " RZ, got=" + rzCount + " in [" + full + "]"));
                continue;
            }

            // (3) p-code emission
            PcodeOp[] pcode;
            try {
                pcode = instr.getPcode();
            } catch (Throwable t) {
                failures.add(failureLine(e, "pcode-crash", t.getClass().getSimpleName()));
                continue;
            }
            if (e.expectsPcode && pcode.length == 0) {
                failures.add(failureLine(e, "empty-pcode", "body should emit p-code [" + full + "]"));
                continue;
            }

            // (4) spot-check: the expected p-code op family appears
            if (!e.spotPcode.isEmpty()) {
                if (!pcodeContains(pcode, e.spotPcode)) {
                    failures.add(failureLine(e, "missing-pcode",
                        "no " + e.spotPcode + " op in p-code for " + e.expected));
                    continue;
                }
            }

            passed++;
        }

        try (PrintWriter pw = new PrintWriter(new FileWriter(resultPath))) {
            pw.println("{");
            pw.println("  \"total\": " + total + ",");
            pw.println("  \"passed\": " + passed + ",");
            pw.println("  \"failed\": " + (total - passed) + ",");
            pw.print("  \"failures\": [");
            for (int i = 0; i < failures.size(); i++) {
                pw.println();
                pw.print("    \"" + escape(failures.get(i)) + "\"");
                if (i + 1 < failures.size()) pw.print(",");
            }
            pw.println();
            pw.println("  ]");
            pw.println("}");
        }

        println(String.format("VerifySynthCubin: %d / %d passed (%d failed)",
            passed, total, total - passed));
        for (int i = 0; i < Math.min(20, failures.size()); i++) {
            println(failures.get(i));
        }
        if (failures.size() > 20) {
            println("  ... and " + (failures.size() - 20) + " more — see " + resultPath);
        }
    }

    private static class Entry {
        long address;
        String expected;
        String opcode;
        String source;
        int regCount;
        int predCount;
        boolean expectsPcode;
        String spotPcode;
    }

    private List<Entry> parseManifest(String json) {
        List<Entry> out = new ArrayList<>();
        int i = 0;
        while (true) {
            int objStart = json.indexOf("{", i);
            if (objStart < 0) break;
            int objEnd = json.indexOf("}", objStart);
            if (objEnd < 0) break;
            String obj = json.substring(objStart + 1, objEnd);
            if (obj.contains("\"address\"")) {
                Entry e = new Entry();
                e.address = parseLong(obj, "address");
                e.expected = parseString(obj, "expected");
                e.opcode = parseString(obj, "opcode");
                e.source = parseString(obj, "source");
                e.regCount = (int) parseLong(obj, "reg_count");
                e.predCount = (int) parseLong(obj, "pred_count");
                e.expectsPcode = parseBool(obj, "expects_pcode");
                e.spotPcode = parseString(obj, "spot_pcode");
                out.add(e);
            }
            i = objEnd + 1;
        }
        return out;
    }

    private long parseLong(String obj, String key) {
        int k = obj.indexOf("\"" + key + "\"");
        if (k < 0) return 0;
        int colon = obj.indexOf(":", k);
        int end = colon + 1;
        while (end < obj.length() && (Character.isDigit(obj.charAt(end))
                || obj.charAt(end) == '-' || obj.charAt(end) == ' ')) {
            end++;
        }
        String num = obj.substring(colon + 1, end).trim();
        if (num.isEmpty()) return 0;
        try {
            return Long.parseLong(num);
        } catch (NumberFormatException ex) {
            return 0;
        }
    }

    private String parseString(String obj, String key) {
        int k = obj.indexOf("\"" + key + "\"");
        if (k < 0) return "";
        int q1 = obj.indexOf("\"", obj.indexOf(":", k) + 1);
        int q2 = obj.indexOf("\"", q1 + 1);
        if (q1 < 0 || q2 < 0) return "";
        return obj.substring(q1 + 1, q2);
    }

    private boolean parseBool(String obj, String key) {
        int k = obj.indexOf("\"" + key + "\"");
        if (k < 0) return false;
        int colon = obj.indexOf(":", k);
        int trueIdx = obj.indexOf("true", colon);
        int falseIdx = obj.indexOf("false", colon);
        // Whichever comes first within ~10 chars
        if (trueIdx >= 0 && trueIdx - colon < 10
            && (falseIdx < 0 || trueIdx < falseIdx)) {
            return true;
        }
        return false;
    }

    private static int countOccurrences(String s, String needle) {
        int n = 0;
        int idx = 0;
        while ((idx = s.indexOf(needle, idx)) >= 0) {
            n++;
            idx += needle.length();
        }
        return n;
    }

    private static boolean pcodeContains(PcodeOp[] ops, String opName) {
        for (PcodeOp op : ops) {
            if (op.getMnemonic().contains(opName)) return true;
        }
        return false;
    }

    private static String failureLine(Entry e, String kind, String detail) {
        return String.format(
            "  at 0x%x  op=%s  expected=%s  kind=%s  %s  (%s)",
            e.address, e.opcode, e.expected, kind, detail, e.source);
    }

    private static String escape(String s) {
        return s.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
