// Variant of DumpUnknown.java that handles both the 16-byte (Volta+) and the
// 8-byte (Pascal) instruction formats correctly. The original DumpUnknown.java
// reads the opcode as bits [11:0] of a 16-byte instruction; that's wrong for
// Pascal where the 16-bit opcode lives at bits [63:48] of an 8-byte word.
//
// Writes /tmp/ghidra_unknown.txt with:
//   "Total: N instructions, M UNKNOWN"
//   one line per distinct UNKNOWN opcode with its count
//
// Usage: -postScript DumpUnknownArch.java <opt-out-path>

import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.LanguageID;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.mem.Memory;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.TreeMap;

public class DumpUnknownArch extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        String outPath = args.length > 0 ? args[0] : "/tmp/ghidra_unknown.txt";

        LanguageID lid = currentProgram.getLanguageID();
        boolean isPascal = lid != null
            && (lid.getIdAsString().endsWith(":sm_60")
                || lid.getIdAsString().endsWith(":sm_61")
                || lid.getIdAsString().endsWith(":sm_62"));

        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        TreeMap<String, Integer> opcodes = new TreeMap<>();
        int total = 0, unknown = 0;

        while (iter.hasNext()) {
            Instruction instr = iter.next();
            total++;
            if (!"UNKNOWN".equals(instr.getMnemonicString())) continue;
            unknown++;
            try {
                // Read only the LOW 64 bits of the instruction. The opcode
                // lives in bits [11:0] (Volta+) or [63:48] (Pascal); both
                // fit inside the low 8 bytes. Reading past byte 7 is wrong
                // because Java's long shift uses (count & 63), so
                // ``bytes[8] << 64`` becomes ``<< 0`` and wraps bytes 8-15
                // into the low bytes — corrupting the extracted opcode
                // (e.g. a real 0xA02 reading as 0xF02, a real 0x80C as
                // 0xA7C). The previous loop ran i=0..15 which triggered
                // exactly that bug on every Volta+ instruction.
                byte[] bytes = new byte[8];
                memory.getBytes(instr.getAddress(), bytes);
                long word = 0;
                for (int i = 0; i < 8; i++) {
                    word |= (((long) bytes[i]) & 0xFF) << (8 * i);
                }
                int opcode;
                if (isPascal) {
                    // 16-bit primary opcode at bits [63:48] of the 8-byte word
                    opcode = (int) ((word >>> 48) & 0xFFFF);
                } else {
                    // 12-bit primary opcode at bits [11:0] of the lower 64
                    opcode = (int) (word & 0xFFF);
                }
                String key = String.format(isPascal ? "0x%04X" : "0x%03X", opcode);
                opcodes.merge(key, 1, Integer::sum);
            } catch (Exception e) {
                // ignore read errors
            }
        }

        try (PrintWriter pw = new PrintWriter(new FileWriter(outPath))) {
            pw.println("Total: " + total + " instructions, " + unknown + " UNKNOWN");
            pw.println();
            pw.println("UNKNOWN opcodes:");
            for (var e : opcodes.entrySet()) {
                pw.println("  " + e.getValue() + "x " + e.getKey());
            }
        }
        println(String.format(
            "DumpUnknownArch: %d total, %d UNKNOWN (%.1f%% decode) -> %s",
            total, unknown, 100.0 * (total - unknown) / Math.max(1, total),
            outPath));
    }
}
