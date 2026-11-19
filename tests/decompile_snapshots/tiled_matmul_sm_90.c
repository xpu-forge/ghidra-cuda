// program: tiled_matmul_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === tiled_matmul ===

/* WARNING: Removing unreachable block (global,0x00000640) */
/* WARNING: Removing unreachable block (global,0x00000350) */
/* WARNING: Removing unreachable block (global,0x00000390) */
/* WARNING: Removing unreachable block (global,0x00000400) */
/* WARNING: Removing unreachable block (global,0x00000550) */
/* WARNING: Removing unreachable block (global,0x000003c0) */
/* WARNING: Removing unreachable block (global,0x000004e0) */
/* WARNING: Removing unreachable block (global,0x00000380) */
/* WARNING: Removing unreachable block (global,0x00000480) */
/* WARNING: Removing unreachable block (global,0x000003a0) */
/* WARNING: Removing unreachable block (global,0x00000530) */
/* WARNING: Removing unreachable block (global,0x000003f0) */
/* WARNING: Removing unreachable block (global,0x00000360) */
/* WARNING: Removing unreachable block (global,0x000004a0) */
/* WARNING: Removing unreachable block (global,0x000002b0) */
/* WARNING: Removing unreachable block (global,0x00000510) */
/* WARNING: Removing unreachable block (global,0x00000410) */
/* WARNING: Removing unreachable block (global,0x000003d0) */
/* WARNING: Removing unreachable block (global,0x00000500) */
/* WARNING: Removing unreachable block (global,0x000004c0) */
/* WARNING: Removing unreachable block (global,0x00000430) */
/* WARNING: Removing unreachable block (global,0x000003e0) */
/* WARNING: Removing unreachable block (global,0x000002d0) */
/* WARNING: Removing unreachable block (global,0x00000250) */
/* WARNING: Removing unreachable block (global,0x00000080) */
/* WARNING: Removing unreachable block (global,0x00000170) */
/* WARNING: Removing unreachable block (global,0x00000230) */
/* WARNING: Removing unreachable block (global,0x00000260) */
/* WARNING: Removing unreachable block (global,0x00000270) */
/* WARNING: Removing unreachable block (global,0x00000300) */
/* WARNING: Removing unreachable block (global,0x000003b0) */
/* WARNING: Removing unreachable block (global,0x00000450) */
/* WARNING: Removing unreachable block (global,0x000005f0) */
/* WARNING: Removing unreachable block (global,0x00000600) */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(void)
{
  int iVar1;
  double dVar2;
  double dVar3;
  double dVar4;
  bool bVar5;
  bool bVar6;
  uint uVar7;
  int iVar8;
  int iVar9;
  undefined1 (*pauVar10) [16];
  int iVar11;
  float *pfVar12;
  undefined1 auVar13 [12];
  undefined1 auVar14 [12];
  long lVar15;
  uint uVar19;
  undefined1 auVar17 [16];
  undefined1 auVar16 [16];
  undefined1 auVar18 [16];
  undefined4 in_R7;
  uint uVar20;
  uint uVar21;
  float fVar22;
  undefined4 uVar23;
  undefined4 uVar24;
  int iVar25;
  int iVar26;
  uint in_threadIdx_x;
  uint in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  fVar22 = 0.0;
  auVar13._8_4_ = in_R7;
  auVar13._4_4_ = in_blockIdx_x;
  iVar8 = in_blockIdx_y * 0x10 + in_threadIdx_y;
  iVar9 = in_blockIdx_x * 0x10 + in_threadIdx_x;
  if (0 < (int)param_8) {
    iVar1 = ReadSpecialReg(0x88);
    uVar20 = iVar8 * param_8 + in_threadIdx_x;
    uVar19 = (int)(param_8 + 0xf) >> 0x1f;
    auVar13._0_4_ = uVar19;
    auVar16._0_8_ = auVar13._0_8_ << 0x20;
    uVar21 = in_blockIdx_x * 0x10 + in_threadIdx_y * param_7 + in_threadIdx_x;
    fVar22 = 0.0;
    auVar16._8_4_ = in_blockIdx_x;
    auVar16._12_4_ = in_R7;
    auVar14._4_8_ = auVar16._8_8_;
    auVar14._0_4_ = uVar19;
    auVar17._0_8_ = auVar14._0_8_ << 0x20;
    auVar17._8_4_ = (uVar19 >> 0x1c) + param_8 + 0xf;
    register0x0000001c = auVar16._8_8_;
    iVar26 = iVar1 * 0x1000000 + 0x800;
    iVar25 = 0;
    pauVar10 = (undefined1 (*) [16])(in_threadIdx_y * 0x40 + iVar1 * 0x1000000 + 0x400);
    iVar11 = in_threadIdx_y * 0x40 + iVar26;
    auVar18._4_12_ = auVar17._4_12_;
    auVar18._0_4_ = (float)iVar11;
    pfVar12 = (float *)(in_threadIdx_x * 4 + iVar26);
    iVar1 = in_threadIdx_x * 4;
    iVar26 = in_threadIdx_x * 4;
    do {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
      uVar24 = 0;
      if (iVar8 < param_6 && in_threadIdx_x < param_8) {
        auVar18._12_4_ = (undefined4)((ulong)param_0 >> 0x20);
        auVar18._8_4_ = (undefined4)param_0;
      }
      if (iVar9 < param_7 && in_threadIdx_y < param_8) {
        auVar18._0_8_ = param_2;
      }
      lVar15 = auVar18._0_8_;
      uVar23 = 0;
      if (iVar8 < param_6 && in_threadIdx_x < param_8) {
        lVar15 = (ulong)uVar20 * 4 + auVar18._8_8_;
        uVar23 = _tiled_matmul;
      }
      if (iVar9 < param_7 && in_threadIdx_y < param_8) {
        uVar24 = *(undefined4 *)((ulong)uVar21 * 4 + lVar15);
      }
      iVar25 = iVar25 + 1;
      in_threadIdx_y = in_threadIdx_y + 0x10;
      in_threadIdx_x = in_threadIdx_x + 0x10;
      uVar20 = uVar20 + 0x10;
      uVar21 = param_7 * 0x10 + uVar21;
                    /* SHARED MEMORY: per-block scratchpad */
      *(undefined4 *)(*pauVar10 + iVar1) = uVar23;
                    /* SHARED MEMORY: per-block scratchpad */
      *(undefined4 *)(iVar26 + iVar11) = uVar24;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar16 = *pauVar10;
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar17 = pauVar10[1];
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)*pfVar12 * (double)auVar16._0_4_ * 1.0;
      dVar3 = dVar2 + (double)fVar22;
      dVar2 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + ((double)fVar22 - (dVar3 - dVar2));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar3 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x10] * (double)auVar16._4_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x20] * (double)auVar16._8_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x30] * (double)auVar16._12_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      auVar16 = pauVar10[2];
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x40] * (double)auVar17._0_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x50] * (double)auVar17._4_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x60] * (double)auVar17._8_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x70] * (double)auVar17._12_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      uVar7 = (uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff;
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      auVar17 = pauVar10[3];
      dVar2 = (double)(float)CONCAT22((short)(uVar7 >> 0x10),(ushort)uVar7);
      dVar3 = (double)pfVar12[0x80] * (double)auVar16._0_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
                    /* SHARED MEMORY: per-block scratchpad */
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0x90] * (double)auVar16._4_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      uVar7 = (uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff;
                    /* SHARED MEMORY: per-block scratchpad */
      auVar18._0_4_ = auVar17._0_4_;
      dVar2 = (double)(float)CONCAT22((short)(uVar7 >> 0x10),(ushort)uVar7);
      dVar3 = (double)pfVar12[0xa0] * (double)auVar16._8_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0xb0] * (double)auVar16._12_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0xc0] * (double)auVar18._0_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0xd0] * (double)auVar17._4_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      auVar18._8_8_ = auVar17._8_8_;
      dVar2 = (double)(float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      dVar3 = (double)pfVar12[0xe0] * (double)auVar17._8_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      fVar22 = (float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
      auVar18._4_4_ = fVar22;
      dVar2 = (double)fVar22;
      dVar3 = (double)pfVar12[0xf0] * (double)auVar17._12_4_ * 1.0;
      dVar4 = dVar3 + dVar2;
      dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
      bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
      fVar22 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
      fVar22 = (float)((uint)!NAN(fVar22) * (int)fVar22 + (uint)NAN(fVar22) * 0x7fffffff);
                    /* __syncthreads() — block-level barrier */
      BarrierSync(0);
    } while (iVar25 < (int)uVar19);
  }
  if (iVar8 < param_6 && iVar9 < param_7) {
    *(float *)((long)(iVar8 * param_7 + iVar9) * 4 + param_4) = fVar22;
    return;
  }
  return;
}

