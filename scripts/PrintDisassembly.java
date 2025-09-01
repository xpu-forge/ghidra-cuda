// Print disassembly listing for all code in the program.
// @category SASS

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;

public class PrintDisassembly extends GhidraScript {

    @Override
    public void run() throws Exception {
        Listing listing = currentProgram.getListing();
        Memory memory = currentProgram.getMemory();

        println("=== SASS Disassembly ===");
        println("Program: " + currentProgram.getName());
        println("Language: " + currentProgram.getLanguageID());
        println("");

        // List memory blocks
        for (MemoryBlock block : memory.getBlocks()) {
            println("Memory block: " + block.getName() +
                    " [" + block.getStart() + " - " + block.getEnd() + "]" +
                    " size=" + block.getSize() +
                    (block.isExecute() ? " EXEC" : "") +
                    (block.isRead() ? " READ" : "") +
                    (block.isWrite() ? " WRITE" : ""));
        }
        println("");

        // Print all instructions
        InstructionIterator iter = listing.getInstructions(true);
        int count = 0;
        while (iter.hasNext()) {
            Instruction instr = iter.next();
            println(String.format("  %s: %s", instr.getAddress(), instr.toString()));
            count++;
        }

        if (count == 0) {
            println("No instructions disassembled. Attempting disassembly at code blocks...");
            for (MemoryBlock block : memory.getBlocks()) {
                if (block.isExecute()) {
                    println("  Executable block: " + block.getName() + " at " + block.getStart());
                    // Print raw bytes
                    byte[] bytes = new byte[(int) Math.min(block.getSize(), 64)];
                    memory.getBytes(block.getStart(), bytes);
                    StringBuilder sb = new StringBuilder("  Raw bytes: ");
                    for (byte b : bytes) {
                        sb.append(String.format("%02x ", b & 0xFF));
                    }
                    println(sb.toString());
                }
            }
        } else {
            println("\nTotal instructions: " + count);
        }

        // Print functions
        println("\n=== Functions ===");
        FunctionIterator funcs = listing.getFunctions(true);
        while (funcs.hasNext()) {
            Function func = funcs.next();
            println("  " + func.getName() + " at " + func.getEntryPoint());
        }
    }
}
