// For each listed offset: rendering + root constructor source file:line.
// @category SASS
import ghidra.app.script.GhidraScript;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.app.plugin.processors.sleigh.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.mem.MemoryBlock;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.List;

public class CtorAt extends GhidraScript {
    @Override
    public void run() throws Exception {
        List<String> offs = Files.readAllLines(Paths.get(getScriptArgs()[0]));
        String out = getScriptArgs()[1];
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
                        StringBuilder sb = new StringBuilder(c.getSourceFile() + ":" + c.getLineno());
                        for (int k = 0; k < root.getNumSubStates(); k++) {
                            ConstructState sub = root.getSubState(k);
                            if (sub != null && sub.getConstructor() != null)
                                sb.append(" ").append(sub.getConstructor().getSourceFile()).append(":").append(sub.getConstructor().getLineno());
                        }
                        s = ins.toString() + "\u0001" + sb;
                    }
                } catch (Exception e) {
                    s = "<none> " + e.getClass().getSimpleName() + ": " + e.getMessage();
                }
                w.println(i + "\t" + s);
            }
        }
    }
}
