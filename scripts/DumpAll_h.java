import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;

public class DumpAll_h extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMPALL_H_OUT");
        if (out == null) out = "/tmp/ghidra_all_h.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            byte[] b = new byte[16];
            StringBuilder hex = new StringBuilder();
            try {
                memory.getBytes(instr.getAddress(), b);
                for (byte x : b) hex.append(String.format("%02x", x));
            } catch (Exception e) { hex.append("?"); }
            StringBuilder ops = new StringBuilder();
            for (int i = 0; i < instr.getNumOperands(); i++) {
                if (i > 0) ops.append(",");
                ops.append(instr.getDefaultOperandRepresentation(i));
            }
            pw.println(instr.getAddress() + "\t" + hex + "\t" + instr.getMnemonicString() + "\t" + ops);
        }
        pw.close();
        println("wrote " + out);
    }
}
