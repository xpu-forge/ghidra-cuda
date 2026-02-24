import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;

public class DumpUnknownAddr extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = System.getenv("DUMP_UNKNOWN_ADDR_OUT");
        if (out == null) out = "/tmp/ghidra_unknown_addr.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(out));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            if (instr.getMnemonicString().equals("UNKNOWN")) {
                byte[] b = new byte[16];
                try { memory.getBytes(instr.getAddress(), b); } catch (Exception e) { continue; }
                int lo16 = (b[0] & 0xFF) | ((b[1] & 0xFF) << 8);
                StringBuilder hex = new StringBuilder();
                for (byte x : b) hex.append(String.format("%02x ", x));
                pw.println(String.format("%s op=0x%03X %s", instr.getAddress(), lo16 & 0xFFF, hex.toString().trim()));
            }
        }
        pw.close();
    }
}
