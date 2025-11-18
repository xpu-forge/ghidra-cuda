// program: simple_add_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === simple_add ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* simple_add(float*, float*, float*, int) */
void simple_add(int param_1)
{
  int iVar1;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar1 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_6 <= iVar1) {
    return;
  }
  *(float *)((long)iVar1 * (long)param_1 + (ulong)param_4) =
       *(float *)((long)iVar1 * (long)param_1 + (ulong)param_2) +
       *(float *)((long)iVar1 * (long)param_1 + (ulong)param_0);
  return;
}

