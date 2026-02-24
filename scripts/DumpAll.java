import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.pcode.PcodeOp;
import java.io.*;

/**
 * Dumps every decoded instruction as address, raw bytes, rendered text and
 * p-code, tab separated, for diffing against nvdisasm at operand level.
 *
 * Output path comes from DUMPALL_OUT (default /tmp/ghidra_all.txt).
 */
public class DumpAll extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMPALL_OUT");
        if (out == null) out = "/tmp/ghidra_all.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            // Read exactly the instruction's own length: 8 bytes on Pascal,
            // 16 on Volta and later. A fixed 16 would splice the next
            // instruction into the Pascal hex and make the dump undiffable.
            byte[] b = new byte[instr.getLength()];
            String hex = "";
            try {
                memory.getBytes(instr.getAddress(), b);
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
