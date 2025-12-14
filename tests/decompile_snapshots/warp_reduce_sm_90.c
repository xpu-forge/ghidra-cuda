// program: warp_reduce_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === warp_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* warp_reduce(float*, float*, int) */
void warp_reduce(int *param_1)
{
  float fVar1;
  float fVar2;
  float fVar3;
  uint in_R31;
  char in_P1;
  uint in_threadIdx_x;
  int in_blockIdx_x;
  BarrierSync(0xa0);
  Nop();
  fVar1 = *(float *)((long)(int)(in_blockIdx_x * *param_1 + (int)param_1) *
                     (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000);
  BarrierSync(0);
  fVar2 = (float)ShflSync(fVar1,param_1,in_R31);
  fVar2 = fVar2 + fVar1;
  fVar1 = (float)ShflSync(fVar2,param_1,in_R31);
  fVar2 = fVar2 + fVar1;
  fVar3 = (float)ShflSync(fVar2,fVar2,in_R31);
  fVar1 = (float)ShflSync(fVar2 + fVar3,fVar2,in_R31);
  fVar1 = fVar2 + fVar3 + fVar1;
  fVar3 = (float)ShflSync(fVar1,fVar2,in_R31);
  VoteAny(fVar2);
  VoteAny(fVar2);
  if (in_P1 != '\0') {
    return;
  }
  Nop();
  if (fVar1 + fVar3 != (float)(in_threadIdx_x & in_R31 & (uint)param_1)) {
    Nop();
    return;
  }
  return;
}

