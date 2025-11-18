// program: saxpy_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(void)
{
  int iVar1;
  float in_threadIdx_x;
  iVar1 = ReadSpecialReg(in_threadIdx_x);
  iVar1 = (int)_UNK_constmem_00000000 * iVar1 + (int)in_threadIdx_x;
  if ((int)_UNK_constmem_00000000 <= iVar1) {
    return;
  }
  *(float *)((long)iVar1 * (long)(int)_UNK_constmem_00000000 + (ulong)(uint)_UNK_constmem_00000000)
       = *(float *)((long)iVar1 * (long)(int)_UNK_constmem_00000000 +
                   (ulong)(uint)_UNK_constmem_00000000) * _UNK_constmem_00000000 + in_threadIdx_x;
  return;
}

