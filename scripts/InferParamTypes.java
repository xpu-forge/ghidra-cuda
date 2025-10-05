// Heuristic type inference for kernel parameters in SASS disassembly.
// Analyzes how constmem parameters (param_0, param_1, ...) are used to infer types.
// @category SASS

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;

import java.util.*;
import java.util.regex.*;

public class InferParamTypes extends GhidraScript {

    private static final String TYPE_POINTER = "pointer";
    private static final String TYPE_INT = "int";
    private static final String TYPE_FLOAT = "float";
    private static final String TYPE_DOUBLE = "double";

    private static class ParamInfo {
        String name;           // e.g., "param_0"
        Address address;       // constmem address
        String inferredType;   // pointer, int, float, double
        String reason;         // why we inferred this type
        boolean isWide;        // spans 8 bytes (64-bit pointer)

        ParamInfo(String name, Address address) {
            this.name = name;
            this.address = address;
            this.inferredType = null;
            this.reason = null;
            this.isWide = false;
        }
    }

    @Override
    public void run() throws Exception {
        Listing listing = currentProgram.getListing();
        SymbolTable symbolTable = currentProgram.getSymbolTable();

        // Step 1: Find all param_* symbols
        Map<String, ParamInfo> params = new LinkedHashMap<>();
        SymbolIterator symIter = symbolTable.getAllSymbols(true);
        while (symIter.hasNext()) {
            if (monitor.isCancelled()) break;
            Symbol sym = symIter.next();
            String symName = sym.getName();
            if (symName != null && symName.matches("param_\\d+")) {
                params.put(symName, new ParamInfo(symName, sym.getAddress()));
            }
        }

        if (params.isEmpty()) {
            println("No param_* symbols found in constmem.");
            return;
        }

        println("Found " + params.size() + " kernel parameters. Analyzing usage...");

        // Step 2: Iterate all instructions and determine how each param is used
        // Map from param name to list of mnemonics that reference it
        Map<String, List<String>> paramMnemonics = new LinkedHashMap<>();
        for (String pName : params.keySet()) {
            paramMnemonics.put(pName, new ArrayList<>());
        }

        Pattern paramPattern = Pattern.compile("param_(\\d+)");

        InstructionIterator instrIter = listing.getInstructions(true);
        while (instrIter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = instrIter.next();
            String mnemonic = instr.getMnemonicString();
            if (mnemonic == null) continue;

            String repr = instr.toString();

            // Check if this instruction references any param
            Matcher matcher = paramPattern.matcher(repr);
            while (matcher.find()) {
                String paramName = "param_" + matcher.group(1);
                if (paramMnemonics.containsKey(paramName)) {
                    paramMnemonics.get(paramName).add(mnemonic);
                }
            }

            // Also check operand references for constmem references
            for (int i = 0; i < instr.getNumOperands(); i++) {
                Reference[] refs = instr.getOperandReferences(i);
                for (Reference ref : refs) {
                    Address toAddr = ref.getToAddress();
                    for (Map.Entry<String, ParamInfo> entry : params.entrySet()) {
                        if (toAddr.equals(entry.getValue().address)) {
                            paramMnemonics.get(entry.getKey()).add(mnemonic);
                        }
                    }
                }
            }

            // Check for cbuf references: c[0x0][offset] where offset*4 maps to a param
            java.util.regex.Matcher cbufMatch =
                java.util.regex.Pattern.compile("c\\[0x0\\]\\[0x([0-9a-f]+)\\]").matcher(repr);
            while (cbufMatch.find()) {
                try {
                    long rawOffset = Long.parseLong(cbufMatch.group(1), 16);
                    long byteOffset = rawOffset * 4;
                    AddressSpace constSpace = currentProgram.getAddressFactory().getAddressSpace("constmem");
                    if (constSpace != null) {
                        Address cbufAddr = constSpace.getAddress(byteOffset);
                        for (Map.Entry<String, ParamInfo> entry : params.entrySet()) {
                            if (cbufAddr.equals(entry.getValue().address)) {
                                paramMnemonics.get(entry.getKey()).add(mnemonic);
                            }
                        }
                    }
                } catch (Exception e) { /* ignore parse errors */ }
            }
        }

        // Step 3: Apply heuristics to infer types
        for (Map.Entry<String, ParamInfo> entry : params.entrySet()) {
            String paramName = entry.getKey();
            ParamInfo info = entry.getValue();
            List<String> mnemonics = paramMnemonics.get(paramName);

            if (mnemonics == null || mnemonics.isEmpty()) {
                continue;
            }

            inferType(info, mnemonics, params);
        }

        // Step 4: Check for consecutive param pairs that form 64-bit pointers
        List<String> sortedParams = new ArrayList<>(params.keySet());
        Collections.sort(sortedParams, (a, b) -> {
            int numA = Integer.parseInt(a.replace("param_", ""));
            int numB = Integer.parseInt(b.replace("param_", ""));
            return numA - numB;
        });

        for (int i = 0; i < sortedParams.size() - 1; i++) {
            ParamInfo current = params.get(sortedParams.get(i));
            ParamInfo next = params.get(sortedParams.get(i + 1));
            if (current.inferredType != null && current.inferredType.equals(TYPE_POINTER)) {
                long addrDiff = next.address.getOffset() - current.address.getOffset();
                if (addrDiff == 4 && (next.inferredType == null || next.inferredType.equals(TYPE_POINTER))) {
                    // Two consecutive 4-byte params likely form a 64-bit pointer
                    // But don't override if next was already classified as a scalar
                    current.isWide = true;
                    current.reason = current.reason + " (64-bit, paired with " + next.name + ")";
                    next.inferredType = TYPE_POINTER;
                    next.reason = "high 32 bits of 64-bit pointer (paired with " + current.name + ")";
                    next.isWide = true;
                }
            }
        }

        // Step 5: Set comments and rename symbols
        int pointerCount = 0;
        int intCount = 0;
        int floatCount = 0;
        int doubleCount = 0;
        int ptrIndex = 0;
        int scalarIndex = 0;

        for (Map.Entry<String, ParamInfo> entry : params.entrySet()) {
            ParamInfo info = entry.getValue();
            if (info.inferredType == null) continue;

            // Build comment
            String comment = buildComment(info);
            listing.setComment(info.address, CodeUnit.PRE_COMMENT, comment);

            // Rename symbol
            String newName = null;
            switch (info.inferredType) {
                case TYPE_POINTER:
                    pointerCount++;
                    newName = "ptr_arg_" + ptrIndex++;
                    break;
                case TYPE_INT:
                    intCount++;
                    newName = "n";
                    if (intCount > 1) {
                        newName = "n_" + (intCount - 1);
                    }
                    break;
                case TYPE_FLOAT:
                    floatCount++;
                    newName = "scalar_arg";
                    if (floatCount > 1) {
                        newName = "scalar_arg_" + (floatCount - 1);
                    }
                    break;
                case TYPE_DOUBLE:
                    doubleCount++;
                    newName = "dbl_arg";
                    if (doubleCount > 1) {
                        newName = "dbl_arg_" + (doubleCount - 1);
                    }
                    break;
            }

            if (newName != null) {
                try {
                    Symbol[] syms = symbolTable.getSymbols(info.address);
                    for (Symbol sym : syms) {
                        if (sym.getName().equals(info.name)) {
                            sym.setName(newName, SourceType.ANALYSIS);
                            break;
                        }
                    }
                } catch (Exception e) {
                    println("Warning: could not rename " + info.name + " to " + newName +
                            ": " + e.getMessage());
                }
            }
        }

        int totalTyped = pointerCount + intCount + floatCount + doubleCount;
        int scalarTotal = intCount + floatCount + doubleCount;
        println("Inferred types for " + totalTyped + " parameters: " +
                pointerCount + " pointers, " + scalarTotal + " scalars (" +
                intCount + " int, " + floatCount + " float" +
                (doubleCount > 0 ? ", " + doubleCount + " double" : "") + ")");
    }

    private void inferType(ParamInfo info, List<String> mnemonics,
                           Map<String, ParamInfo> allParams) {
        // Check heuristics in priority order
        // IMPORTANT: check scalar types BEFORE pointer, because text matching
        // for IMAD.WIDE can false-positive on params that are merely near
        // the cbuf_src operand in the instruction text.

        // Int: used in ISETP/UISETP (comparison / bounds check)
        for (String m : mnemonics) {
            if (m.contains("ISETP") || m.contains("UISETP")) {
                info.inferredType = TYPE_INT;
                info.reason = "bounds check (comparison)";
                return;
            }
        }

        // Float: used in FFMA/FMUL/FADD
        for (String m : mnemonics) {
            if (m.startsWith("FFMA") || m.startsWith("FMUL") || m.startsWith("FADD") ||
                m.startsWith("FSETP")) {
                info.inferredType = TYPE_FLOAT;
                info.reason = "used in FP arithmetic";
                return;
            }
        }

        // Double: used in DFMA/DMUL/DADD
        for (String m : mnemonics) {
            if (m.startsWith("DFMA") || m.startsWith("DMUL") || m.startsWith("DADD")) {
                info.inferredType = TYPE_DOUBLE;
                info.reason = null;
                return;
            }
        }

        // Pointer: used as base address for LDG/STG
        for (String m : mnemonics) {
            if (m.startsWith("LDG") || m.startsWith("STG") || m.startsWith("LD") || m.startsWith("ST")) {
                info.inferredType = TYPE_POINTER;
                info.reason = "used as memory address";
                return;
            }
        }

        // Pointer: used in IMAD.WIDE (pointer arithmetic)
        for (String m : mnemonics) {
            if (m.contains("IMAD") && m.contains("WIDE")) {
                info.inferredType = TYPE_POINTER;
                info.reason = "base for indexed access";
                return;
            }
        }

        // Fallback: used in any integer op -> int
        for (String m : mnemonics) {
            if (m.startsWith("IMAD") || m.startsWith("IADD") || m.startsWith("LEA") ||
                m.startsWith("MOV") || m.startsWith("SHF")) {
                info.inferredType = TYPE_INT;
                info.reason = "used in integer operations";
                return;
            }
        }
    }

    private String buildComment(ParamInfo info) {
        switch (info.inferredType) {
            case TYPE_POINTER:
                if (info.reason != null && info.reason.contains("base for indexed access")) {
                    return "PARAM TYPE: pointer (base for indexed access)" +
                           (info.isWide ? "\n  64-bit pointer (spans 8 bytes)" : "");
                }
                if (info.reason != null && info.reason.contains("high 32 bits")) {
                    return "PARAM TYPE: pointer (" + info.reason + ")";
                }
                return "PARAM TYPE: pointer (used as memory address)" +
                       (info.isWide ? "\n  64-bit pointer (spans 8 bytes)" : "");
            case TYPE_INT:
                if (info.reason != null && info.reason.contains("bounds check")) {
                    return "PARAM TYPE: int (bounds check against thread index)";
                }
                return "PARAM TYPE: int (" + info.reason + ")";
            case TYPE_FLOAT:
                return "PARAM TYPE: float (used in FP arithmetic)";
            case TYPE_DOUBLE:
                return "PARAM TYPE: double";
            default:
                return "PARAM TYPE: unknown";
        }
    }
}
