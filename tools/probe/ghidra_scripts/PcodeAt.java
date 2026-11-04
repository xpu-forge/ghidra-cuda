// For each listed offset: rendering, then its p-code (CALLOTHER names resolved).
// @category SASS
import ghidra.app.script.GhidraScript;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.program.model.address.Address;
import ghidra.program.model.lang.Language;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.pcode.Varnode;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.List;

public class PcodeAt extends GhidraScript {
    private String vn(Varnode v, Language lang) {
        if (v == null) return "-";
        String sp = v.getAddress().getAddressSpace().getName();
        String s = sp + "[0x" + Long.toHexString(v.getOffset()) + "]:" + v.getSize();
        if (v.isRegister()) {
            ghidra.program.model.lang.Register r = lang.getRegister(v.getAddress(), v.getSize());
            if (r != null) s += "(" + r.getName() + ")";
        }
        return s;
    }

    @Override
    public void run() throws Exception {
        List<String> offs = Files.readAllLines(Paths.get(getScriptArgs()[0]));
        String out = getScriptArgs()[1];
        Language lang = currentProgram.getLanguage();
        PseudoDisassembler pd = new PseudoDisassembler(currentProgram);
        MemoryBlock b = currentProgram.getMemory().getBlocks()[0];
        // 64-bit words sit in the instruction slots of their bundle (see
        // islot in sass_pascal_base.sinc); 128-bit languages have no islot
        ghidra.program.model.lang.Register slot = currentProgram.getLanguage().getRegister("islot");
        if (slot != null) {
            for (String o : offs) {
                if (o.isEmpty()) continue;
                Address x = b.getStart().add(Long.parseLong(o.trim()));
                currentProgram.getProgramContext().setValue(slot, x, x.add(7), java.math.BigInteger.ONE);
            }
        }
        try (PrintWriter w = new PrintWriter(out)) {
            for (int i = 0; i < offs.size(); i++) {
                if (offs.get(i).isEmpty()) continue;
                Address a = b.getStart().add(Long.parseLong(offs.get(i).trim()));
                StringBuilder sb = new StringBuilder();
                try {
                    PseudoInstruction ins = pd.disassemble(a);
                    if (ins == null) { sb.append("<none>"); }
                    else {
                        sb.append(ins.toString());
                        for (PcodeOp op : ins.getPcode()) {
                            sb.append("\u0001");
                            if (op.getOutput() != null) sb.append(vn(op.getOutput(), lang)).append(" = ");
                            sb.append(op.getMnemonic());
                            int k0 = 0;
                            if (op.getOpcode() == PcodeOp.CALLOTHER) {
                                sb.append(" ").append(lang.getUserDefinedOpName((int) op.getInput(0).getOffset()));
                                k0 = 1;
                            }
                            int oc = op.getOpcode();
                            if (oc == PcodeOp.LOAD || oc == PcodeOp.STORE) {
                                sb.append(" space(").append(currentProgram.getAddressFactory()
                                    .getAddressSpace((int) op.getInput(0).getOffset()).getName()).append(")");
                                k0 = 1;
                            }
                            for (int k = k0; k < op.getNumInputs(); k++) sb.append(" ").append(vn(op.getInput(k), lang));
                        }
                    }
                } catch (Exception e) {
                    sb.setLength(0);
                    sb.append("<none> " + e.getClass().getSimpleName());
                }
                w.println(i + "\t" + sb);
            }
        }
    }
}
