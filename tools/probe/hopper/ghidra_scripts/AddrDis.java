// Disassemble at each listed byte offset independently; one line per offset.
// @category SASS
import ghidra.app.script.GhidraScript;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.program.model.address.Address;
import ghidra.program.model.mem.MemoryBlock;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.List;

public class AddrDis extends GhidraScript {
    @Override
    public void run() throws Exception {
        List<String> offs = Files.readAllLines(Paths.get(getScriptArgs()[0]));
        String out = getScriptArgs()[1];
        PseudoDisassembler pd = new PseudoDisassembler(currentProgram);
        MemoryBlock b = currentProgram.getMemory().getBlocks()[0];
        try (PrintWriter w = new PrintWriter(out)) {
            for (int i = 0; i < offs.size(); i++) {
                if (offs.get(i).isEmpty()) continue;
                Address a = b.getStart().add(Long.parseLong(offs.get(i).trim()));
                String s;
                try {
                    PseudoInstruction ins = pd.disassemble(a);
                    s = ins == null ? "<none>" : ins.toString() + "\u0001" + ins.getNumOperands();
                } catch (Exception e) {
                    s = "<none> " + e.getClass().getSimpleName() + ": " + e.getMessage();
                }
                w.println(i + "\t" + s);
            }
        }
    }
}
