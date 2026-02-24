import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.pcode.PcodeOp;
import java.io.*;

/**
 * Dumps p-code for decoded instructions, optionally filtered to one mnemonic
 * prefix, so a constructor's semantics can be checked rather than just its
 * rendered text.
 *
 * DUMPPCODE_OUT   output path (default /tmp/ghidra_pcode.txt)
 * DUMPPCODE_MNEM  mnemonic prefix filter (default: no filter)
 */
public class DumpPcode extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMPPCODE_OUT");
        if (out == null) out = "/tmp/ghidra_pcode.txt";
        String want = System.getenv("DUMPPCODE_MNEM");
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            if (want != null && !instr.getMnemonicString().startsWith(want)) continue;
            byte[] b = new byte[instr.getLength()];
            StringBuilder hex = new StringBuilder();
            try { memory.getBytes(instr.getAddress(), b); for (byte x : b) hex.append(String.format("%02x", x)); }
            catch (Exception e) { hex.append("?"); }
            pw.println("=== " + instr.getAddress() + " " + hex + " " + instr.toString());
            for (PcodeOp op : instr.getPcode()) pw.println("    " + op.toString());
        }
        pw.close();
        println("wrote " + out);
    }
}
