// program: shared_reduce_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === shared_reduce ===

/* WARNING: Removing unreachable block (global,0x00000280) */
/* WARNING: Removing unreachable block (global,0x00000190) */
/* WARNING: Removing unreachable block (global,0x000001c0) */
/* WARNING: Removing unreachable block (global,0x000001a0) */
/* WARNING: Removing unreachable block (global,0x00000170) */
/* WARNING: Removing unreachable block (global,0x00000130) */
/* WARNING: Removing unreachable block (global,0x000000b0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Removing unreachable block (global,0x00000050) */
/* WARNING: Removing unreachable block (global,0x00000020) */
/* WARNING: Removing unreachable block (global,0x00000080) */
/* WARNING: Removing unreachable block (global,0x000000f0) */
/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
void shared_reduce(void)
{
  int iVar1;
  double dVar2;
  double dVar3;
  bool bVar4;
  bool bVar5;
  float *pfVar6;
  uint uVar7;
  uint uVar8;
  float fVar9;
  uint in_threadIdx_x;
  uint in_blockIdx_x;
  fVar9 = 0.0;
  iVar1 = in_blockIdx_x * DAT_constmem_00000360 + in_threadIdx_x;
  if (iVar1 < (int)DAT_constmem_00000390) {
    fVar9 = *(float *)((long)iVar1 * 4 + DAT_constmem_00000380);
  }
  iVar1 = ReadSpecialReg(0x88);
  pfVar6 = (float *)(in_threadIdx_x * 4 + iVar1 * 0x1000000 + 0x400);
                    /* SHARED MEMORY: per-block scratchpad */
  *pfVar6 = fVar9;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(0);
  uVar8 = DAT_constmem_00000360;
  if (1 < DAT_constmem_00000360) {
    do {
      uVar7 = (uint)((ulong)uVar8 * 0x80000000 >> 0x20);
      if (in_threadIdx_x < uVar7) {
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
        dVar2 = (double)pfVar6[uVar7] * 1.0 * 1.0;
        dVar3 = dVar2 + (double)*pfVar6;
        dVar2 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + ((double)*pfVar6 - (dVar3 - dVar2));
        bVar4 = dVar2 != 0.0 && ((ulong)dVar3 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar2);
        fVar9 = (float)(double)(((long)dVar3 + (ulong)(bVar4 && bVar5)) - (ulong)(bVar4 && !bVar5));
                    /* SHARED MEMORY: per-block scratchpad */
        *pfVar6 = (float)((uint)!NAN(fVar9) * (int)fVar9 + (uint)NAN(fVar9) * 0x7fffffff);
      }
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
      bVar4 = 3 < uVar8;
      uVar8 = uVar7;
    } while (bVar4);
  }
  if (in_threadIdx_x == 0) {
    iVar1 = ReadSpecialReg(0x88);
                    /* SHARED MEMORY: per-block scratchpad */
    *(undefined4 *)((ulong)in_blockIdx_x * 4 + DAT_constmem_00000388) =
         *(undefined4 *)(iVar1 * 0x1000000 + 0x400);
    return;
  }
  return;
}

