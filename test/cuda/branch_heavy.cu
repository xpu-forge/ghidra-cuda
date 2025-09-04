__global__ void branch_heavy(const int* input, int* output, int n) {
    int tid = blockIdx.x * blockDim.x + threadIdx.x;
    if (tid >= n) return;

    int val = input[tid];
    int result = 0;

    // Switch/case with many branches
    switch (val & 0x7) {
        case 0: result = val * 2; break;
        case 1: result = val + 42; break;
        case 2: result = val ^ 0xFF; break;
        case 3: result = val >> 3; break;
        case 4: result = val * val; break;
        case 5: result = val - 17; break;
        case 6: result = ~val; break;
        case 7: result = val | 0xDEAD; break;
    }

    // Nested if/else
    if (val > 0) {
        if (val > 100) {
            if (val > 1000) {
                result += val / 7;
            } else {
                result += val / 3;
            }
        } else {
            if (val > 50) {
                result += val * 5;
            } else {
                result += val + val;
            }
        }
    } else {
        if (val < -100) {
            result -= val * 2;
        } else {
            result -= val;
        }
    }

    // Conditional with thread divergence
    if (tid % 2 == 0) {
        result = result + 1;
    } else {
        result = result - 1;
    }

    // Loop with early exit
    for (int i = 0; i < 10; i++) {
        if (result > 10000) break;
        result = result * 2 + i;
    }

    // Ternary chains
    result = (result > 0) ? ((result > 500) ? result / 2 : result) : -result;

    output[tid] = result;
}
