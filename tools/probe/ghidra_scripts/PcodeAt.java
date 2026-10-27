// For each listed offset: rendering, then the instruction's p-code ops.
// @category SASS
import ghidra.app.script.GhidraScript;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.program.model.address.Address;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.pcode.PcodeOp;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.List;

public class PcodeAt extends GhidraScript {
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
                StringBuilder sb = new StringBuilder();
                try {
                    PseudoInstruction ins = pd.disassemble(a);
                    if (ins == null) {
                        sb.append("<none>");
                    } else {
                        sb.append(ins.toString());
                        for (PcodeOp op : ins.getPcode()) {
                            String t = op.toString();
                            int oc = op.getOpcode();
                            if (oc == PcodeOp.LOAD || oc == PcodeOp.STORE) {
                                // name the space instead of its numeric id
                                long id = op.getInput(0).getOffset();
                                ghidra.program.model.address.AddressSpace sp =
                                    currentProgram.getAddressFactory().getAddressSpace((int) id);
                                String n = sp == null ? "?" : sp.getName();
                                String c = op.getInput(0).toString();
                                t = t.replace(c, "(space, " + n + ")");
                            }
                            sb.append("\u0001").append(t);
                        }
                    }
                } catch (Exception e) {
                    sb.append("<none> ").append(e.getClass().getSimpleName());
                }
                w.println(i + "\t" + sb);
            }
        }
    }
}
