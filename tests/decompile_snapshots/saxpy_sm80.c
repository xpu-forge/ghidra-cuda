// program: saxpy_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(int *param_1)
{
  float *pfVar1;
  int iVar2;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar2 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_0 <= iVar2) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  iVar2 = Hfma2(0,iVar2,param_1);
  pfVar1 = (float *)((long)*param_1 * (long)iVar2 + (ulong)param_4);
  *pfVar1 = *(float *)((long)*param_1 * (long)iVar2 + (ulong)param_2) * ::param_1 + *pfVar1;
  return;
}

