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
  float *pfVar1;
  uint uVar2;
  int iVar3;
  float fVar4;
  float fVar5;
  float fVar6;
  float fVar7;
  uint in_R31;
  char in_P1;
  uint in_threadIdx_x;
  undefined4 *in_blockIdx_x;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  uVar2 = (int)in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if ((int)uVar2 < param_4) {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    iVar3 = Hfma2(0,*in_blockIdx_x,uVar2);
    in_blockIdx_x = *(undefined4 **)((long)(int)uVar2 * (long)iVar3 + (ulong)param_0);
  }
                    /* WARP SHUFFLE: inter-lane data exchange
                       WARP REDUCTION: sum across 5 shuffle steps (32 lanes) */
  fVar4 = (float)ShflSync(in_blockIdx_x,uVar2,in_R31);
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar5 = (float)ShflSync(fVar4 + (float)in_blockIdx_x,uVar2,in_R31);
  fVar5 = fVar4 + (float)in_blockIdx_x + fVar5;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar4 = (float)ShflSync(fVar5,uVar2,in_R31);
  fVar4 = fVar5 + fVar4;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar6 = (float)ShflSync(fVar4,uVar2,in_R31);
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar7 = (float)ShflSync(fVar4 + fVar6,uVar2,in_R31);
  fVar7 = fVar4 + fVar6 + fVar7;
  VoteAny(uVar2);
  iVar3 = VoteAny(uVar2);
  if (in_P1 != '\0') {
    return;
  }
  pfVar1 = (float *)((long)(int)(CONCAT44(uVar2,iVar3) >> ((uint)fVar4 & 0x1f)) *
                     (long)(int)(iVar3 * (int)fVar5 + uVar2) + (ulong)param_2);
  *pfVar1 = fVar7;
  if (fVar7 == (float)(in_threadIdx_x & in_R31 & uVar2)) {
    return;
  }
  *(float *)((long)(int)(CONCAT44(POPCOUNT(uVar2),iVar3) >> ((uint)fVar4 & 0x1f)) *
             (long)_UNK_constmem_00000000 + ((ulong)pfVar1 & 0xffffffff)) = (float)POPCOUNT(uVar2);
  return;
}

