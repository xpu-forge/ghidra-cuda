// program: shared_reduce_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === shared_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x0000020c) overlaps instruction at (global,0x00000200)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
undefined4 shared_reduce(int *param_1,undefined4 param_2,float *param_3,undefined4 param_4)
{
  undefined4 uVar1;
  float *pfVar2;
  float fVar3;
  float *pfVar4;
  int iVar5;
  char in_P0;
  char in_P1;
  int in_blockIdx_x;
  pfVar2 = (float *)CONCAT44(param_4,param_3);
  Nop();
  if (in_P0 == '\0') {
    pfVar2 = (float *)((long)(int)(in_blockIdx_x * *param_1 + (int)param_1) *
                       (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000);
    param_3 = (float *)pfVar2;
    param_1 = (int *)*pfVar2;
  }
  fVar3 = (float)((ulong)pfVar2 >> 0x20);
  iVar5 = ReadSpecialReg(param_1);
  Nop();
  Nop();
  pfVar4 = (float *)(iVar5 * 2 + (int)param_1);
  *pfVar4 = (float)param_1;
  BarrierSync(param_1);
  Nop();
  if (in_P1 == '\0') {
    param_3 = (float *)((int)param_1 * _UNK_constmem_00000000 + (int)pfVar4);
    fVar3 = *pfVar4;
  }
  uVar1 = (undefined4)((ZEXT48(param_1) << 0x20) >> (_UNK_constmem_00000000 & 0x1f));
  if (in_P1 == '\0') {
    *pfVar4 = fVar3 + *param_3;
  }
  BarrierSync(uVar1);
  Nop();
  if (in_P1 == '\0') {
    if (in_P0 == '\0') {
      ReadSpecialReg(uVar1);
      Nop();
      return uVar1;
    }
    return uVar1;
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

