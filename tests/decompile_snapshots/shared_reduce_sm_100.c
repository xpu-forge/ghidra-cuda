// program: shared_reduce_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === shared_reduce ===

/* WARNING: Instruction at (global,0x0000020c) overlaps instruction at (global,0x00000200)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
uint shared_reduce(uint param_1)
{
  int iVar1;
  float *pfVar2;
  char in_P0;
  char in_P1;
  Nop();
  iVar1 = ReadSpecialReg(param_1);
  Nop();
  Nop();
  pfVar2 = (float *)(_UNK_constmem_00000000 + iVar1 + param_1);
  *pfVar2 = (float)(iVar1 + param_1);
  BarrierSync(param_1);
  Nop();
  if (in_P1 == '\0') {
    *pfVar2 = *(float *)((int)(((ulong)param_1 << 0x20) >> (_UNK_constmem_00000000 & 0x1f)) +
                        (int)pfVar2) + *pfVar2;
  }
  BarrierSync(param_1);
  Nop();
  if (in_P1 == '\0') {
    if (in_P0 == '\0') {
      ReadSpecialReg(param_1);
      Nop();
      return param_1;
    }
    return param_1;
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

