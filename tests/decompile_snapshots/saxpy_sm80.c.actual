// program: saxpy_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(undefined4 param_1)
{
  int iVar1;
  int in_threadIdx_x;
  int in_blockIdx_x;
  Nop();
  iVar1 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_0 <= iVar1) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  Hfma2(0,iVar1,param_1);
  Nop();
  return;
}

