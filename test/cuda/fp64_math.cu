__global__ void fp64_math(const double* input, double* output, int n) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;
    if (tid >= n) return;

    double x = input[tid];

    // FP64 square root
    double s = sqrt(x);

    // FP64 fused multiply-add: fma(a, b, c) = a*b + c
    double f = fma(x, 3.14159265358979323846, s);

    // FP64 division
    double d = f / (x + 1.0);

    // FP64 multiply and add chain
    double r = d * 2.718281828459045 + x;

    // FP64 reciprocal sqrt (via 1.0 / sqrt)
    double rsqrt_val = 1.0 / sqrt(x + 0.001);

    // FP64 absolute value and negate
    double abs_val = fabs(r);
    double neg_val = -abs_val;

    // FP64 min/max
    double mn = fmin(r, s);
    double mx = fmax(d, f);

    // Combine results to prevent dead code elimination
    output[tid] = neg_val + rsqrt_val + mn + mx;
}
