import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.pcode.PcodeOp;
import java.io.*;

public class DumpAll_g extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMPALL_G_OUT");
        if (out == null) out = "/tmp/ghidra_all_g.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            byte[] b = new byte[16];
            String hex = "";
            try { memory.getBytes(instr.getAddress(), b);
                  StringBuilder sb = new StringBuilder();
                  for (byte x : b) sb.append(String.format("%02x", x));
                  hex = sb.toString();
            } catch (Exception e) { hex = ""; }
            StringBuilder p = new StringBuilder();
            try {
                for (PcodeOp op : instr.getPcode()) { p.append(op.toString()); p.append(" | "); }
            } catch (Exception e) { p.append("PCODE_ERR"); }
            pw.println(instr.getAddress() + "\t" + hex + "\t" + instr.toString() + "\t" + p.toString());
        }
        pw.close();
        println("wrote " + out);
    }
}
