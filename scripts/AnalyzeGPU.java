// Run all GPU-specific analysis scripts on the current program.
// @category SASS

import ghidra.app.script.GhidraScript;

public class AnalyzeGPU extends GhidraScript {

    @Override
    public void run() throws Exception {
        println("=== GPU Analysis Suite ===");
        println("");

        println("--- 1. Divergence Analysis ---");
        runScript("AnnotateDivergence.java");
        println("");

        println("--- 2. Shuffle / Warp Communication ---");
        runScript("AnnotateShuffles.java");
        println("");

        println("--- 3. Memory Access Patterns ---");
        runScript("AnalyzeMemoryPatterns.java");
        println("");

        println("--- 4. Tensor Core Operations ---");
        runScript("AnnotateTensorOps.java");
        println("");

        println("--- 5. Parameter Type Inference ---");
        runScript("InferParamTypes.java");
        println("");

        println("=== GPU Analysis Complete ===");
    }
}
