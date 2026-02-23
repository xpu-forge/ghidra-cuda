import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;

/**
 * Dumps every decoded instruction (address, raw 64-bit little-endian word,
 * rendered text) to /tmp/ghidra_all_e.txt, and the UNKNOWN subset to
 * /tmp/ghidra_unknown_addr_e.txt. Used to diff Ghidra's Pascal decode against
 * nvdisasm ground truth at operand level.
 */
public class DumpUnknownAddr_e extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter pu = new PrintWriter(new FileWriter("/tmp/ghidra_unknown_addr_e.txt"));
        PrintWriter pa = new PrintWriter(new FileWriter("/tmp/ghidra_all_e.txt"));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            byte[] b = new byte[8];
            long w = 0;
            try {
                memory.getBytes(instr.getAddress(), b);
                for (int i = 7; i >= 0; i--) w = (w << 8) | (b[i] & 0xFFL);
            } catch (Exception e) { }
            String line = String.format("%s %016x %s", instr.getAddress(), w, instr.toString());
            pa.println(line);
            if (instr.getMnemonicString().equals("UNKNOWN")) pu.println(line);
        }
        pu.close();
        pa.close();
        println("wrote /tmp/ghidra_all_e.txt and /tmp/ghidra_unknown_addr_e.txt");
    }
}
