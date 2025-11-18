// program: warp_reduce_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === warp_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* warp_reduce(float*, float*, int) */
void warp_reduce(uint param_1)
{
  float *pfVar1;
  float fVar2;
  float fVar3;
  int iVar4;
  uint uVar5;
  float fVar6;
  uint in_R31;
  uint *puVar7;
  char in_P1;
  uint in_threadIdx_x;
  iVar4 = ReadSpecialReg(param_1);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  uVar5 = _UNK_constmem_00000000 * iVar4 + param_1;
  fVar2 = *(float *)((long)(int)uVar5 * (long)(int)_UNK_constmem_00000000 +
                    (ulong)_UNK_constmem_00000000);
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
                    /* WARP SHUFFLE: inter-lane data exchange
                       WARP REDUCTION: sum across 5 shuffle steps (32 lanes) */
  fVar3 = (float)ShflSync(fVar2,param_1,in_R31);
  fVar3 = fVar3 + fVar2;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar2 = (float)ShflSync(fVar3,param_1,in_R31);
  fVar3 = fVar3 + fVar2;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar6 = (float)ShflSync(fVar3,fVar3,in_R31);
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar2 = (float)ShflSync(fVar3 + fVar6,fVar3,in_R31);
  fVar2 = fVar3 + fVar6 + fVar2;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar6 = (float)ShflSync(fVar2,fVar3,in_R31);
  fVar2 = fVar2 + fVar6;
  VoteAny(fVar3);
  puVar7 = (uint *)VoteAny(fVar3);
  if (in_P1 != '\0') {
    return;
  }
  iVar4 = (int)(CONCAT44(fVar3,puVar7) >> (in_R31 & 0x1f)) + uVar5;
  uVar5 = (uint)(CONCAT44(iVar4,puVar7) >> (uVar5 & 0x1f));
  pfVar1 = (float *)((long)(int)uVar5 * (long)(int)_UNK_constmem_00000000 + (ulong)*puVar7);
  *pfVar1 = fVar2;
  if (fVar2 != (float)(in_threadIdx_x & in_R31 & param_1)) {
    iVar4 = POPCOUNT(iVar4);
    *(float *)((long)(int)(CONCAT44(iVar4,puVar7) >> (uVar5 & 0x1f)) *
               (long)(int)_UNK_constmem_00000000 + ((ulong)pfVar1 & 0xffffffff)) = (float)iVar4;
    return;
  }
  return;
}

