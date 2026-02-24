import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;

public class DumpUnknown extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMP_UNKNOWN_OUT");
        if (out == null) out = "/tmp/ghidra_unknown.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        int total = 0, unknown = 0;
        java.util.Map<String, Integer> opcodes = new java.util.TreeMap<>();

        while (iter.hasNext()) {
            Instruction instr = iter.next();
            total++;
            if (instr.getMnemonicString().equals("UNKNOWN")) {
                unknown++;
                // Read the raw bytes to get the opcode
                try {
                    byte[] bytes = new byte[16];
                    memory.getBytes(instr.getAddress(), bytes);
                    // opcode is bits [11:0] of the first 8 bytes (little-endian)
                    int lo16 = (bytes[0] & 0xFF) | ((bytes[1] & 0xFF) << 8);
                    int opcode = lo16 & 0xFFF;
                    String key = String.format("0x%03X", opcode);
                    opcodes.merge(key, 1, Integer::sum);
                } catch (Exception e) {
                    // ignore read errors
                }
            }
        }

        pw.println("Total: " + total + " instructions, " + unknown + " UNKNOWN");
        pw.println();
        pw.println("UNKNOWN opcodes:");
        for (var entry : opcodes.entrySet()) {
            pw.println("  " + entry.getValue() + "x " + entry.getKey());
        }
        pw.close();
        println("Unknown analysis written to " + out);
    }
}
