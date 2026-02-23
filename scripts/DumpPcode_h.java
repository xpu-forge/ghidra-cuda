import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.pcode.PcodeOp;
import java.io.*;

public class DumpPcode_h extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMPPCODE_H_OUT");
        if (out == null) out = "/tmp/ghidra_pcode_h.txt";
        String want = System.getenv("DUMPPCODE_H_MNEM");
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            String m = instr.getMnemonicString();
            if (want != null && !m.startsWith(want)) continue;
            byte[] b = new byte[16];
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
