// program: saxpy_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(void)
{
  int iVar1;
  float *pfVar2;
  float *in_threadIdx_x;
  iVar1 = ReadSpecialReg(in_threadIdx_x);
  pfVar2 = (float *)(_UNK_constmem_00000000 * iVar1 + (int)in_threadIdx_x);
  if ((int)*in_threadIdx_x <= (int)pfVar2) {
    return;
  }
  *(float *)((long)(int)pfVar2 * (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000)
       = *(float *)((long)(int)pfVar2 * (long)(int)_UNK_constmem_00000000 +
                   (ulong)_UNK_constmem_00000000) * *in_threadIdx_x + (float)in_threadIdx_x;
  return;
}

