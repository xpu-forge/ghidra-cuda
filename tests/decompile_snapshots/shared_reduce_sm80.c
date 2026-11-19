// program: shared_reduce_sm80.cubin
// language: SASS:LE:64:sm_80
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
  float fVar4;
  bool bVar5;
  undefined1 auVar6 [16];
  undefined4 uVar7;
  uint uVar8;
  float *pfVar9;
  undefined4 *puVar10;
  float in_R4;
  int iVar12;
  undefined1 auVar11 [16];
  undefined4 in_R8;
  int in_threadIdx_x;
  uint in_blockIdx_x;
  uVar7 = 0;
  auVar6._4_4_ = in_threadIdx_x;
  auVar6._0_4_ = in_blockIdx_x;
  auVar6._8_4_ = in_R8;
  auVar6._12_4_ = 0;
  auVar11 = auVar6 << 0x20;
  uVar8 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  puVar10 = (undefined4 *)(ulong)uVar8;
  if ((int)uVar8 < param_4) {
    puVar10 = (undefined4 *)((long)(int)uVar8 * 4 + param_0);
    uVar7 = *puVar10;
  }
  uVar8 = (uint)(((ulong)_UNK_constmem_00000000 << 0x1f) >> 0x20);
                    /* SHARED MEMORY: per-block scratchpad */
  *(undefined4 *)(in_threadIdx_x * 4) = uVar7;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(0);
  if (uVar8 != 0) {
    pfVar9 = (float *)puVar10;
    do {
      iVar12 = auVar11._8_4_;
      bVar5 = iVar12 < (int)uVar8;
      if (bVar5) {
        pfVar9 = (float *)(uVar8 * 4 + in_threadIdx_x * 4);
                    /* SHARED MEMORY: per-block scratchpad */
        in_R4 = *(float *)(iVar12 * 4);
      }
      uVar8 = (uint)(((ulong)uVar8 << 0x1f) >> 0x20);
                    /* SHARED MEMORY: per-block scratchpad */
      if (bVar5) {
        auVar11._0_4_ = *pfVar9;
        dVar1 = (double)in_R4 * 1.0 * 1.0;
        dVar2 = dVar1 + (double)auVar11._0_4_;
        dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)auVar11._0_4_ - (dVar2 - dVar1));
        bVar5 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar3 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar4 = (float)(double)(((long)dVar2 + (ulong)(bVar5 && bVar3)) - (ulong)(bVar5 && !bVar3));
        in_R4 = (float)((uint)!NAN(fVar4) * (int)fVar4 + (uint)NAN(fVar4) * 0x7fffffff);
                    /* SHARED MEMORY: per-block scratchpad */
        *(float *)(iVar12 * 4) = in_R4;
      }
      in_blockIdx_x = auVar11._4_4_;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
    } while (uVar8 != 0);
  }
  if (in_threadIdx_x == 0) {
                    /* SHARED MEMORY: per-block scratchpad */
    *(undefined4 *)((ulong)in_blockIdx_x * 4 + param_2) = uShared00000000;
    return;
  }
  return;
}

