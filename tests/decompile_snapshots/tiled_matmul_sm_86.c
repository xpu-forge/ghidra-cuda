// program: tiled_matmul_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === tiled_matmul ===

/* WARNING: Removing unreachable block (global,0x000002e0) */
/* WARNING: Removing unreachable block (global,0x00000340) */
/* WARNING: Removing unreachable block (global,0x000003b0) */
/* WARNING: Removing unreachable block (global,0x000004a0) */
/* WARNING: Removing unreachable block (global,0x00000310) */
/* WARNING: Removing unreachable block (global,0x000003d0) */
/* WARNING: Removing unreachable block (global,0x000002c0) */
/* WARNING: Removing unreachable block (global,0x00000390) */
/* WARNING: Removing unreachable block (global,0x00000300) */
/* WARNING: Removing unreachable block (global,0x00000420) */
/* WARNING: Removing unreachable block (global,0x000002b0) */
/* WARNING: Removing unreachable block (global,0x00000440) */
/* WARNING: Removing unreachable block (global,0x000003f0) */
/* WARNING: Removing unreachable block (global,0x00000380) */
/* WARNING: Removing unreachable block (global,0x00000470) */
/* WARNING: Removing unreachable block (global,0x00000320) */
/* WARNING: Removing unreachable block (global,0x00000370) */
/* WARNING: Removing unreachable block (global,0x00000330) */
/* WARNING: Removing unreachable block (global,0x000002f0) */
/* WARNING: Removing unreachable block (global,0x000002a0) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x000001a0) */
/* WARNING: Removing unreachable block (global,0x000000c0) */
/* WARNING: Removing unreachable block (global,0x000000a0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Removing unreachable block (global,0x000001c0) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x00000350) */
/* WARNING: Removing unreachable block (global,0x00000410) */
/* WARNING: Removing unreachable block (global,0x00000360) */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(void)
{
  double dVar1;
  double dVar2;
  double dVar3;
  long lVar4;
  int iVar5;
  undefined1 (*pauVar6) [16];
  int iVar7;
  int iVar8;
  int iVar9;
  bool bVar10;
  bool bVar11;
  bool bVar12;
  bool bVar13;
  int iVar14;
  undefined1 auVar15 [12];
  undefined4 *puVar16;
  undefined4 in_R6;
  undefined1 auVar17 [16];
  undefined1 auVar18 [16];
  undefined1 auVar19 [16];
  undefined4 in_R8;
  undefined1 auVar20 [12];
  undefined4 in_R9;
  undefined4 in_R10;
  undefined1 auVar21 [16];
  undefined1 auVar22 [16];
  undefined4 in_R11;
  uint uVar23;
  uint uVar24;
  undefined4 uVar25;
  float fVar26;
  int iVar27;
  uint in_threadIdx_x;
  uint in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  auVar21._4_4_ = in_R9;
  auVar21._0_4_ = in_R8;
  auVar21._8_4_ = in_R10;
  auVar21._12_4_ = in_R11;
  auVar19._12_4_ = in_blockIdx_x;
  auVar19._8_4_ = in_R6;
  fVar26 = 0.0;
  iVar8 = in_blockIdx_x * 0x10 + in_threadIdx_x;
  iVar9 = in_blockIdx_y * 0x10 + in_threadIdx_y;
  if (0 < (int)param_8) {
    iVar7 = param_8 + 0xf;
    fVar26 = 0.0;
    pauVar6 = (undefined1 (*) [16])(in_threadIdx_y * 0x40);
    uVar23 = iVar9 * param_8 + in_threadIdx_x;
    uVar24 = in_blockIdx_x * 0x10 + in_threadIdx_y * param_7 + in_threadIdx_x;
    iVar5 = in_threadIdx_x * 4;
    iVar14 = (int)(((ulong)(uint)(iVar7 >> 0x1f) << 4) >> 0x20) + iVar7;
    auVar19._4_4_ = iVar14;
    auVar19._0_4_ = (float)iVar7;
    iVar27 = 0;
    iVar7 = in_threadIdx_x * 4;
    do {
      puVar16 = auVar19._0_8_;
      bVar12 = in_threadIdx_x < param_8;
      auVar20 = auVar21._0_12_;
      bVar13 = in_threadIdx_y < param_8;
      bVar10 = iVar9 < param_6;
      bVar11 = iVar8 < param_7;
      uVar25 = 0;
      if (bVar10 && bVar12) {
        auVar17._4_12_ = auVar19._4_12_;
        auVar17._0_4_ = 4;
        puVar16 = auVar17._0_8_;
      }
      if (bVar11 && bVar13) {
        auVar20._4_4_ = 4;
        auVar20._0_4_ = auVar21._0_4_;
        auVar20._8_4_ = auVar21._8_4_;
      }
      auVar22._12_4_ = 0;
      auVar22._0_12_ = auVar20;
      if (bVar10 && bVar12) {
        puVar16 = (undefined4 *)((ulong)uVar23 * ((ulong)puVar16 & 0xffffffff) + param_0);
      }
      if (bVar11 && bVar13) {
        lVar4 = (ulong)uVar24 * (ulong)auVar20._4_4_ + param_2;
        auVar15._8_4_ = auVar20._8_4_;
        auVar15._0_8_ = lVar4;
        auVar22._8_8_ = auVar15._4_8_ >> 0x20;
        auVar22._0_8_ = lVar4;
      }
      if (bVar10 && bVar12) {
        auVar22._12_4_ = *puVar16;
      }
      if (bVar11 && bVar13) {
        uVar25 = *auVar22._0_8_;
      }
      iVar27 = iVar27 + 1;
      in_threadIdx_y = in_threadIdx_y + 0x10;
      in_threadIdx_x = in_threadIdx_x + 0x10;
      uVar23 = uVar23 + 0x10;
                    /* SHARED MEMORY: per-block scratchpad */
      *(int *)(*pauVar6 + iVar5) = auVar22._12_4_;
                    /* SHARED MEMORY: per-block scratchpad */
      *(undefined4 *)((int)(*pauVar6 + iVar5) + 0x400) = uVar25;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar19 = *pauVar6;
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar17 = pauVar6[1];
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar21 = pauVar6[2];
      dVar1 = (double)*(float *)(iVar7 + 0x400) * (double)auVar19._0_4_ * 1.0;
      dVar2 = dVar1 + (double)fVar26;
      dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar26 - (dVar2 - dVar1));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar2 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x440) * (double)auVar19._4_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x480) * (double)auVar19._8_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x4c0) * (double)auVar19._12_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar22 = pauVar6[3];
      auVar18._0_4_ = auVar17._0_4_;
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x500) * (double)auVar18._0_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x540) * (double)auVar17._4_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      auVar18._8_8_ = auVar17._8_8_;
      auVar18._4_4_ = 0x10;
                    /* SHARED MEMORY: per-block scratchpad */
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x580) * (double)auVar17._8_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      uVar24 = param_7 * 0x10 + uVar24;
                    /* SHARED MEMORY: per-block scratchpad */
      auVar19._4_12_ = auVar18._4_12_;
      auVar19._0_4_ = *(float *)(iVar7 + 0x7c0);
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x5c0) * (double)auVar17._12_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x600) * (double)auVar21._0_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x640) * (double)auVar21._4_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x680) * (double)auVar21._8_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x6c0) * (double)auVar21._12_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x700) * (double)auVar22._0_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x740) * (double)auVar22._4_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)*(float *)(iVar7 + 0x780) * (double)auVar22._8_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      dVar1 = (double)(float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
      dVar2 = (double)auVar19._0_4_ * (double)auVar22._12_4_ * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar10 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar11 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar26 = (float)(double)(((long)dVar3 + (ulong)(bVar10 && bVar11)) -
                              (ulong)(bVar10 && !bVar11));
      fVar26 = (float)((uint)!NAN(fVar26) * (int)fVar26 + (uint)NAN(fVar26) * 0x7fffffff);
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
    } while (iVar27 < iVar14 >> 4);
  }
  if (iVar9 < param_6 && iVar8 < param_7) {
    *(float *)((long)(iVar9 * param_7 + iVar8) * 4 + param_4) = fVar26;
    return;
  }
  return;
}

