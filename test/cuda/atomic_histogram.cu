__global__ void atomic_histogram(const int* data, int* hist, int* max_val, int n, int num_bins) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;

    if (tid < n) {
        int val = data[tid];
        int bin = val % num_bins;

        // atomicAdd to increment histogram bin
        atomicAdd(&hist[bin], 1);

        // atomicMax to track maximum value
        atomicMax(max_val, val);

        // atomicCAS to set a flag (first thread to see value > 1000 sets flag)
        if (val > 1000) {
            atomicCAS(&hist[num_bins], 0, tid);
        }

        // atomicExch to store last writer
        atomicExch(&hist[num_bins + 1], tid);

        // atomicMin for minimum
        atomicMin(&hist[num_bins + 2], val);
    }
}
