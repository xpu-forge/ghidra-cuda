// program: simple_add_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === simple_add ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* simple_add(float*, float*, float*, int) */
void simple_add(undefined4 param_1)
{
  undefined4 in_R4;
  int in_threadIdx_x;
  int in_blockIdx_x;
  Nop();
  if (param_6 <= in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  Hfma2(0,in_R4,param_1);
  Nop();
  return;
}

