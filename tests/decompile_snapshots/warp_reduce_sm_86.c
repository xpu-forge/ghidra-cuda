// program: warp_reduce_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === warp_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* warp_reduce(float*, float*, int) */
void warp_reduce(void)
{
  uint uVar1;
  float fVar2;
  int in_R3;
  float fVar3;
  uint in_R31;
  char in_P1;
  uint in_threadIdx_x;
  float in_blockIdx_x;
  BarrierSync(0x90);
  uVar1 = (int)in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if ((int)uVar1 < _UNK_constmem_00000170) {
    Nop();
    in_blockIdx_x = *(float *)((long)(int)uVar1 * (long)in_R3 + (ulong)_UNK_constmem_00000160);
  }
  BarrierSync(0);
  fVar2 = (float)ShflSync(in_blockIdx_x,uVar1,in_R31);
  fVar3 = (float)ShflSync(fVar2 + in_blockIdx_x,uVar1,in_R31);
  fVar3 = fVar2 + in_blockIdx_x + fVar3;
  fVar2 = (float)ShflSync(fVar3,uVar1,in_R31);
  fVar3 = fVar3 + fVar2;
  fVar2 = (float)ShflSync(fVar3,uVar1,in_R31);
  fVar3 = fVar3 + fVar2;
  fVar2 = (float)ShflSync(fVar3,uVar1,in_R31);
  VoteAny(uVar1);
  VoteAny(uVar1);
  if (in_P1 != '\0') {
    return;
  }
  Nop();
  if (fVar3 + fVar2 == (float)(in_threadIdx_x & in_R31 & uVar1)) {
    return;
  }
  Nop();
  Nop();
  return;
}

