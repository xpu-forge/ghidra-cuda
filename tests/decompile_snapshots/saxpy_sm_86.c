// program: saxpy_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(void)
{
  int in_threadIdx_x;
  int in_blockIdx_x;
  Nop();
  if (param_0 <= in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x) {
    return;
  }
  Nop();
  Nop();
  return;
}

