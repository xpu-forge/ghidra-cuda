// program: saxpy_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === saxpy ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(void)
{
  char in_P0;
  undefined4 in_threadIdx_x;
  ReadSpecialReg(in_threadIdx_x);
  Nop();
  if (in_P0 != '\0') {
    return;
  }
  Nop();
  return;
}

