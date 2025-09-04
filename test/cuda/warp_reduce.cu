__global__ void warp_reduce(float* input, float* output, int n) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;
    float val = (tid < n) ? input[tid] : 0.0f;

    // Warp-level reduction using __shfl_down_sync
    unsigned mask = 0xffffffff;
    for (int offset = 16; offset > 0; offset >>= 1) {
        val += __shfl_down_sync(mask, val, offset);
    }

    // Check if any thread in warp has non-zero value
    int has_value = __any_sync(mask, val != 0.0f);

    // Get ballot of threads with positive values
    unsigned ballot = __ballot_sync(mask, val > 0.0f);

    // Lane 0 writes result
    int lane = threadIdx.x & 31;
    if (lane == 0) {
        output[tid / 32] = val;
        // Store ballot and has_value to prevent optimization
        if (has_value) {
            output[n / 32 + tid / 32] = (float)__popc(ballot);
        }
    }
}
