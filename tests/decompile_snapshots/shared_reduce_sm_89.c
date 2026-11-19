// program: shared_reduce_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === shared_reduce ===

/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x00000150) */
/* WARNING: Removing unreachable block (global,0x00000190) */
/* WARNING: Removing unreachable block (global,0x00000170) */
/* WARNING: Removing unreachable block (global,0x00000130) */
/* WARNING: Removing unreachable block (global,0x000000e0) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x000000b0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
void shared_reduce(void)
{
  double dVar1;
  double dVar2;
  bool bVar3;
  bool bVar4;
  float fVar5;
  bool bVar6;
  undefined1 auVar7 [16];
  undefined4 uVar8;
  uint uVar9;
  float *pfVar10;
  undefined4 *puVar11;
  float in_R4;
  undefined1 auVar12 [16];
  undefined4 in_R8;
  int in_threadIdx_x;
  uint in_blockIdx_x;
  uVar8 = 0;
  auVar7._4_4_ = in_threadIdx_x;
  auVar7._0_4_ = in_blockIdx_x;
  auVar7._8_4_ = in_R8;
  auVar7._12_4_ = 0;
  auVar12 = auVar7 << 0x20;
  uVar9 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  puVar11 = (undefined4 *)(ulong)uVar9;
  if ((int)uVar9 < param_4) {
    puVar11 = (undefined4 *)((long)(int)uVar9 * 4 + param_0);
    uVar8 = *puVar11;
  }
  uVar9 = (uint)(((ulong)_UNK_constmem_00000000 << 0x1f) >> 0x20);
                    /* SHARED MEMORY: per-block scratchpad */
  *(undefined4 *)(in_threadIdx_x * 4) = uVar8;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(0);
  if (uVar9 != 0) {
    pfVar10 = (float *)puVar11;
    do {
      bVar6 = auVar12._8_4_ < (int)uVar9;
      if (bVar6) {
        pfVar10 = (float *)(uVar9 * 4 + in_threadIdx_x * 4);
                    /* SHARED MEMORY: per-block scratchpad */
        in_R4 = *(float *)(auVar12._8_4_ * 4);
      }
      uVar9 = (uint)(((ulong)uVar9 << 0x1f) >> 0x20);
                    /* SHARED MEMORY: per-block scratchpad */
      if (bVar6) {
        auVar12._0_4_ = *pfVar10;
        dVar1 = (double)in_R4 * 1.0 * 1.0;
        dVar2 = dVar1 + (double)auVar12._0_4_;
        dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)auVar12._0_4_ - (dVar2 - dVar1));
        bVar3 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar5 = (float)(double)(((long)dVar2 + (ulong)(bVar3 && bVar4)) - (ulong)(bVar3 && !bVar4));
        in_R4 = (float)((uint)!NAN(fVar5) * (int)fVar5 + (uint)NAN(fVar5) * 0x7fffffff);
      }
      in_blockIdx_x = auVar12._4_4_;
                    /* SHARED MEMORY: per-block scratchpad */
      if (bVar6) {
        *(float *)(auVar12._8_4_ * 4) = in_R4;
      }
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
    } while (uVar9 != 0);
  }
  if (in_threadIdx_x == 0) {
                    /* SHARED MEMORY: per-block scratchpad */
    *(undefined4 *)((ulong)in_blockIdx_x * 4 + param_2) = uShared00000000;
    return;
  }
  return;
}

