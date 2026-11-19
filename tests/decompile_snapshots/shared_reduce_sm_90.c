// program: shared_reduce_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === shared_reduce ===

/* WARNING: Removing unreachable block (global,0x00000260) */
/* WARNING: Removing unreachable block (global,0x00000190) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Removing unreachable block (global,0x00000170) */
/* WARNING: Removing unreachable block (global,0x00000130) */
/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x000000e0) */
/* WARNING: Removing unreachable block (global,0x000000a0) */
/* WARNING: Removing unreachable block (global,0x00000080) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
void shared_reduce(undefined4 param_1,undefined4 param_2,undefined4 param_3,undefined4 param_4)
{
  int *piVar1;
  double dVar2;
  double dVar3;
  double dVar4;
  bool bVar5;
  int *piVar6;
  bool bVar7;
  int iVar8;
  float *pfVar9;
  float fVar10;
  int iVar11;
  uint uVar12;
  int in_threadIdx_x;
  uint in_blockIdx_x;
  piVar1 = (int *)CONCAT44(param_4,param_3);
  iVar8 = 0;
  iVar11 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (iVar11 < ::param_4) {
    piVar1 = (int *)((long)iVar11 * 4 + param_0);
    iVar8 = *piVar1;
  }
  iVar11 = ReadSpecialReg(0x88);
  uVar12 = (uint)(((ulong)_UNK_constmem_00000000 << 0x1f) >> 0x20);
  piVar6 = (int *)(in_threadIdx_x * 4 + iVar11 * 0x1000000 + 0x400);
                    /* SHARED MEMORY: per-block scratchpad */
  *piVar6 = iVar8;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(0);
  if (uVar12 != 0) {
    do {
      bVar7 = in_threadIdx_x < (int)uVar12;
      if (bVar7) {
                    /* SHARED MEMORY: per-block scratchpad */
        piVar1 = (int *)CONCAT44(*piVar6,piVar6 + uVar12);
      }
      fVar10 = (float)((ulong)piVar1 >> 0x20);
      pfVar9 = (float *)piVar1;
      uVar12 = (uint)(((ulong)uVar12 << 0x1f) >> 0x20);
                    /* SHARED MEMORY: per-block scratchpad */
      if (bVar7) {
        piVar1 = (int *)CONCAT44(fVar10,*pfVar9);
        dVar2 = (double)*pfVar9;
        dVar3 = (double)fVar10 * 1.0 * 1.0;
        dVar4 = dVar3 + dVar2;
        dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
        bVar7 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
        fVar10 = (float)(double)(((long)dVar4 + (ulong)(bVar7 && bVar5)) - (ulong)(bVar7 && !bVar5))
        ;
                    /* SHARED MEMORY: per-block scratchpad */
        *piVar6 = (uint)!NAN(fVar10) * (int)fVar10 + (uint)NAN(fVar10) * 0x7fffffff;
      }
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
    } while (uVar12 != 0);
  }
  if (in_threadIdx_x == 0) {
    iVar8 = ReadSpecialReg(0x88);
                    /* SHARED MEMORY: per-block scratchpad */
    *(undefined4 *)((ulong)in_blockIdx_x * 4 + ::param_2) =
         *(undefined4 *)(iVar8 * 0x1000000 + 0x400);
    return;
  }
  return;
}

