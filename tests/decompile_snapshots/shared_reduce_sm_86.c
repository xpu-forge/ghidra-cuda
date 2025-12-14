// program: shared_reduce_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === shared_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
void shared_reduce(int *param_1,undefined4 param_2,undefined4 param_3,int param_4)
{
  int iVar1;
  float *pfVar3;
  float *pfVar4;
  int iVar5;
  float fVar6;
  uint in_R10;
  undefined4 in_R63;
  bool bVar7;
  char in_P1;
  float *in_threadIdx_x;
  ulong uVar2;
  pfVar4 = (float *)(*param_1 * _UNK_constmem_00000000 + (int)in_threadIdx_x);
  bVar7 = (int)pfVar4 < _UNK_constmem_00000170;
  Nop();
  if (bVar7) {
    pfVar3 = (float *)((long)(int)pfVar4 * (long)param_4 + (ulong)_UNK_constmem_00000160);
    pfVar4 = (float *)pfVar3;
    param_1 = (int *)*pfVar3;
  }
  Nop();
  fVar6 = (float)(CONCAT44(param_1,in_R63) >> (in_R10 & 0x1f));
  Nop();
  *in_threadIdx_x = (float)param_1;
  BarrierSync(param_1);
  if (in_P1 != '\0') {
    uVar2 = CONCAT44(param_1,in_threadIdx_x) >> ((uint)pfVar4 & 0x1f);
    iVar1 = (int)uVar2;
    iVar5 = iVar1;
    do {
      Nop();
      if (in_P1 == '\0') {
        pfVar4 = (float *)(iVar5 + iVar1);
        fVar6 = *in_threadIdx_x;
      }
      iVar5 = (int)((uVar2 << 0x20) >> (in_R10 & 0x1f));
      if (in_P1 == '\0') {
        fVar6 = fVar6 + *pfVar4;
        *in_threadIdx_x = fVar6;
      }
      BarrierSync(iVar1);
      Nop();
    } while (in_P1 != '\0');
  }
  if (!bVar7) {
    return;
  }
  Nop();
  return;
}

