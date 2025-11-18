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
  uint uVar1;
  float *pfVar2;
  int iVar3;
  float fVar4;
  float fVar5;
  int *piVar6;
  float fVar7;
  uint in_R31;
  uint *puVar8;
  char in_P1;
  uint in_threadIdx_x;
  int in_blockIdx_x;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  piVar6 = (int *)(in_blockIdx_x * *param_1 + (int)param_1);
  fVar4 = *(float *)((long)(int)piVar6 * (long)(int)_UNK_constmem_00000000 +
                    (ulong)_UNK_constmem_00000000);
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
                    /* WARP SHUFFLE: inter-lane data exchange
                       WARP REDUCTION: sum across 5 shuffle steps (32 lanes) */
  fVar5 = (float)ShflSync(fVar4,param_1,in_R31);
  fVar5 = fVar5 + fVar4;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar4 = (float)ShflSync(fVar5,param_1,in_R31);
  fVar5 = fVar5 + fVar4;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar7 = (float)ShflSync(fVar5,fVar5,in_R31);
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar4 = (float)ShflSync(fVar5 + fVar7,fVar5,in_R31);
  fVar4 = fVar5 + fVar7 + fVar4;
                    /* WARP SHUFFLE: inter-lane data exchange */
  fVar7 = (float)ShflSync(fVar4,fVar5,in_R31);
  fVar4 = fVar4 + fVar7;
  VoteAny(fVar5);
  puVar8 = (uint *)VoteAny(fVar5);
  if (in_P1 != '\0') {
    return;
  }
  iVar3 = (int)(CONCAT44(fVar5,puVar8) >> (in_R31 & 0x1f)) + (int)piVar6;
  uVar1 = (uint)(CONCAT44(iVar3,puVar8) >> ((uint)piVar6 & 0x1f));
  pfVar2 = (float *)((long)(int)uVar1 * (long)(int)_UNK_constmem_00000000 + (ulong)*puVar8);
  *pfVar2 = fVar4;
  if (fVar4 != (float)(in_threadIdx_x & in_R31 & (uint)param_1)) {
    iVar3 = POPCOUNT(iVar3);
    *(float *)((long)(int)(CONCAT44(iVar3,puVar8) >> (uVar1 & 0x1f)) *
               (long)(int)_UNK_constmem_00000000 + ((ulong)pfVar2 & 0xffffffff)) = (float)iVar3;
    return;
  }
  return;
}

