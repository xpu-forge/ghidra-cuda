// program: warp_reduce_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === warp_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* warp_reduce(float*, float*, int) */
void warp_reduce(void)
{
  uint uVar1;
  int iVar2;
  float fVar3;
  float fVar4;
  uint in_R31;
  char in_P1;
  uint in_threadIdx_x;
  undefined4 *in_blockIdx_x;
  BarrierSync(0x90);
  uVar1 = (int)in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if ((int)uVar1 < _UNK_constmem_00000170) {
    iVar2 = Hfma2(0,*in_blockIdx_x,uVar1);
    in_blockIdx_x = *(undefined4 **)((long)(int)uVar1 * (long)iVar2 + (ulong)_UNK_constmem_00000160)
    ;
  }
  BarrierSync(0);
  fVar3 = (float)ShflSync(in_blockIdx_x,uVar1,in_R31);
  fVar4 = (float)ShflSync(fVar3 + (float)in_blockIdx_x,uVar1,in_R31);
  fVar4 = fVar3 + (float)in_blockIdx_x + fVar4;
  fVar3 = (float)ShflSync(fVar4,uVar1,in_R31);
  fVar4 = fVar4 + fVar3;
  fVar3 = (float)ShflSync(fVar4,uVar1,in_R31);
  fVar4 = fVar4 + fVar3;
  fVar3 = (float)ShflSync(fVar4,uVar1,in_R31);
  VoteAny(uVar1);
  VoteAny(uVar1);
  if (in_P1 != '\0') {
    return;
  }
  Nop();
  if (fVar4 + fVar3 == (float)(in_threadIdx_x & in_R31 & uVar1)) {
    return;
  }
  Nop();
  Nop();
  return;
}

