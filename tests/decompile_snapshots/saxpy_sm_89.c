// program: saxpy_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(int *param_1)
{
  float *pfVar1;
  int in_threadIdx_x;
  int in_blockIdx_x;
  if (param_0 <= in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x) {
    return;
  }
  pfVar1 = (float *)((long)*param_1 * (long)(int)param_1 + (ulong)param_4);
  *pfVar1 = *(float *)((long)*param_1 * (long)(int)param_1 + (ulong)param_2) * ::param_1 + *pfVar1;
  return;
}

