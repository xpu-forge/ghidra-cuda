// For each listed offset: rendering, root constructor file:line, p-code (one line, ' ; '-separated).
// @category SASS
import ghidra.app.script.GhidraScript;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.app.plugin.processors.sleigh.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.pcode.Varnode;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.*;

public class PcodeAt extends GhidraScript {
    String vn(Varnode v, Map<Long, Integer> uq) {
        if (v == null) return "-";
        if (v.isUnique()) {
            Integer k = uq.get(v.getOffset());
            if (k == null) { k = uq.size(); uq.put(v.getOffset(), k); }
            return "u" + k + ":" + v.getSize();
        }
        if (v.isRegister()) {
            ghidra.program.model.lang.Register r = currentProgram.getLanguage().getRegister(v.getAddress(), v.getSize());
            return "%" + (r != null ? r.getName() : "reg") + "@" + Long.toHexString(v.getOffset()) + ":" + v.getSize();
        }
        if (v.isConstant()) return "#" + Long.toHexString(v.getOffset()) + ":" + v.getSize();
        return v.getAddress().getAddressSpace().getName() + "[" + Long.toHexString(v.getOffset()) + "]:" + v.getSize();
    }
    @Override
    public void run() throws Exception {
        List<String> offs = Files.readAllLines(Paths.get(getScriptArgs()[0]));
        String out = getScriptArgs()[1];
        PseudoDisassembler pd = new PseudoDisassembler(currentProgram);
        MemoryBlock b = currentProgram.getMemory().getBlocks()[0];
        // 64-bit words sit in the instruction slots of their bundle (see
        // pslot in sass_pascal_base.sinc)
        ghidra.program.model.lang.Register slot = currentProgram.getLanguage().getRegister("pslot");
        if (slot != null) {
            for (String o : offs) {
                if (o.isEmpty()) continue;
                Address x = b.getStart().add(Long.parseLong(o.trim()));
                currentProgram.getProgramContext().setValue(slot, x, x.add(7), java.math.BigInteger.valueOf(2));
            }
        }
        SleighLanguage lang = (SleighLanguage) currentProgram.getLanguage();
        try (PrintWriter w = new PrintWriter(out)) {
            for (int i = 0; i < offs.size(); i++) {
                if (offs.get(i).isEmpty()) continue;
                Address a = b.getStart().add(Long.parseLong(offs.get(i).trim()));
                String s;
                try {
                    PseudoInstruction ins = pd.disassemble(a);
                    if (ins == null) { s = "<none>"; }
                    else {
                        SleighParserContext ctx = (SleighParserContext) ins.getParserContext();
                        java.lang.reflect.Method gm = SleighParserContext.class.getDeclaredMethod("getRootState");
                        gm.setAccessible(true);
                        ConstructState root = (ConstructState) gm.invoke(ctx);
                        Constructor c = root.getConstructor();
                        StringBuilder sb = new StringBuilder();
                        Map<Long, Integer> uq = new HashMap<>();
                        for (PcodeOp op : ins.getPcode()) {
                            sb.append(" ; ");
                            if (op.getOutput() != null) sb.append(vn(op.getOutput(), uq)).append(" = ");
                            sb.append(op.getMnemonic());
                            for (int k = 0; k < op.getNumInputs(); k++) {
                                Varnode v = op.getInput(k);
                                if (k == 0 && op.getOpcode() == PcodeOp.CALLOTHER)
                                    sb.append(" ").append(lang.getUserDefinedOpName((int) v.getOffset()));
                                else if (k == 0 && (op.getOpcode() == PcodeOp.LOAD || op.getOpcode() == PcodeOp.STORE))
                                    sb.append(" ").append(currentProgram.getAddressFactory().getAddressSpace((int) v.getOffset()).getName());
                                else sb.append(" ").append(vn(v, uq));
                            }
                        }
                        s = ins.toString() + "\u0001" + c.getSourceFile() + ":" + c.getLineno() + "\u0001" + Long.toHexString(ins.getAddress().getOffset()) + ":" + ins.getLength() + "\u0001" + sb;
                    }
                } catch (Exception e) {
                    s = "<none> " + e.getClass().getSimpleName() + ": " + e.getMessage();
                }
                w.println(i + "\t" + s.replace("\n", " "));
            }
        }
    }
}
