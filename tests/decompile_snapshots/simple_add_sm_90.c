// program: simple_add_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === simple_add ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* simple_add(float*, float*, float*, int) */
void simple_add(void)
{
  int iVar1;
  int *piVar2;
  int *in_threadIdx_x;
  iVar1 = ReadSpecialReg(in_threadIdx_x);
  piVar2 = (int *)(_UNK_constmem_00000000 * iVar1 + (int)in_threadIdx_x);
  if (*in_threadIdx_x <= (int)piVar2) {
    return;
  }
  *(float *)((long)(int)piVar2 * (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000)
       = *(float *)((long)(int)piVar2 * (long)(int)_UNK_constmem_00000000 +
                   (ulong)_UNK_constmem_00000000) +
         *(float *)((long)(int)piVar2 * (long)(int)_UNK_constmem_00000000 +
                   (ulong)_UNK_constmem_00000000);
  return;
}

