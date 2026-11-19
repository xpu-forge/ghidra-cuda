// program: matmul_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === matmul ===

/* WARNING: Removing unreachable block (global,0x00000950) */
/* WARNING: Removing unreachable block (global,0x000006b0) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x00000190) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Removing unreachable block (global,0x00000080) */
/* WARNING: Removing unreachable block (global,0x000000e0) */
/* WARNING: Removing unreachable block (global,0x00000120) */
/* WARNING: Removing unreachable block (global,0x000005d0) */
/* WARNING: Removing unreachable block (global,0x00000a60) */
/* WARNING: Removing unreachable block (global,0x00000bd0) */
/* WARNING: Removing unreachable block (global,0x00000880) */
/* WARNING: Removing unreachable block (global,0x00000b00) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  double dVar1;
  double dVar2;
  double dVar3;
  bool bVar4;
  bool bVar5;
  bool bVar6;
  float *pfVar7;
  float *pfVar8;
  float *pfVar9;
  float *pfVar10;
  float *pfVar11;
  float *pfVar12;
  float *pfVar13;
  float *pfVar14;
  float *pfVar15;
  float *pfVar16;
  float *pfVar17;
  float *pfVar18;
  float *pfVar19;
  float *pfVar20;
  int iVar21;
  ulong uVar22;
  int iVar23;
  ulong uVar24;
  float *pfVar25;
  undefined4 uVar26;
  float fVar27;
  int iVar28;
  uint uVar29;
  int iVar30;
  int iVar31;
  float fVar32;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  iVar23 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  iVar30 = in_blockIdx_y * DAT_constmem_00000004 + in_threadIdx_y;
  if ((int)param_6 <= iVar30 || (int)param_6 <= iVar23) {
    return;
  }
  iVar30 = iVar30 * param_6;
  fVar32 = 0.0;
  if ((int)param_6 < 1) goto LAB_global_00000c20;
  uVar29 = param_6 & 3;
  fVar32 = 0.0;
  iVar28 = 0;
  if (2 < param_6 - 1) {
    iVar31 = param_6 - uVar29;
    pfVar25 = (float *)((long)iVar23 * 4 + param_2);
    fVar32 = 0.0;
    iVar28 = 0;
    uVar24 = param_0;
    if (0 < iVar31) {
      bVar4 = true;
      if (0xc < iVar31) {
        bVar4 = false;
        uVar22 = param_0;
        do {
          pfVar7 = pfVar25 + (int)param_6;
          pfVar20 = (float *)((long)iVar30 * 4 + uVar22);
          pfVar19 = pfVar7 + (int)param_6;
          pfVar8 = pfVar19 + (int)param_6;
          pfVar9 = pfVar8 + (int)param_6;
          pfVar10 = pfVar9 + (int)param_6;
          pfVar11 = pfVar10 + (int)param_6;
          pfVar12 = pfVar11 + (int)param_6;
          pfVar13 = pfVar12 + (int)param_6;
          pfVar14 = pfVar13 + (int)param_6;
          pfVar15 = pfVar14 + (int)param_6;
          pfVar16 = pfVar15 + (int)param_6;
          pfVar17 = pfVar16 + (int)param_6;
          pfVar18 = pfVar17 + (int)param_6;
          dVar1 = (double)*pfVar25 * (double)*pfVar20 * 1.0;
          dVar3 = dVar1 + (double)fVar32;
          dVar1 = (dVar1 - (dVar3 - (dVar3 - dVar1))) + ((double)fVar32 - (dVar3 - dVar1));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar3 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar7 * (double)pfVar20[1] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar19 * (double)pfVar20[2] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar8 * (double)pfVar20[3] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          pfVar7 = pfVar18 + (int)param_6;
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar9 * (double)pfVar20[4] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar10 * (double)pfVar20[5] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar11 * (double)pfVar20[6] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar12 * (double)pfVar20[7] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          iVar31 = iVar31 + -0x10;
          uVar24 = (uVar22 & 0xffffffff) + 0x40;
          uVar26 = (undefined4)uVar24;
          iVar28 = iVar28 + 0x10;
          iVar21 = (int)(uVar22 >> 0x20) + (uint)(uVar24 >> 0x20 != 0);
          uVar22 = CONCAT44(iVar21,uVar26);
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar13 * (double)pfVar20[8] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar14 * (double)pfVar20[9] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar15 * (double)pfVar20[10] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar16 * (double)pfVar20[0xb] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar17 * (double)pfVar20[0xc];
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar18 * (double)pfVar20[0xd] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)*pfVar7 * (double)pfVar20[0xe] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          pfVar25 = pfVar7 + (int)param_6 + (int)param_6;
          dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff)
          ;
          dVar3 = (double)pfVar7[(int)param_6] * (double)pfVar20[0xf] * 1.0;
          dVar2 = dVar3 + dVar1;
          dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
          bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
          bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
          fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) -
                                  (ulong)(bVar6 && !bVar5));
          fVar32 = (float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
          uVar24 = CONCAT44(iVar21,uVar26);
        } while (0xc < iVar31);
      }
      if (4 < iVar31) {
        pfVar7 = pfVar25 + (int)param_6;
        fVar27 = *pfVar25;
        pfVar20 = pfVar7 + (int)param_6;
        pfVar19 = (float *)((long)iVar30 * 4 + uVar24);
        pfVar8 = pfVar20 + (int)param_6;
        pfVar9 = pfVar8 + (int)param_6;
        pfVar10 = pfVar9 + (int)param_6;
        pfVar11 = pfVar10 + (int)param_6;
        uVar22 = (uVar24 & 0xffffffff) + 0x20;
        bVar4 = false;
        iVar28 = iVar28 + 8;
        iVar31 = iVar31 + -8;
        uVar24 = CONCAT44((int)(uVar24 >> 0x20) + (uint)(uVar22 >> 0x20 != 0),(int)uVar22);
        pfVar25 = pfVar11 + (int)param_6 + (int)param_6;
        dVar1 = (double)fVar27 * (double)*pfVar19 * 1.0;
        dVar3 = dVar1 + (double)fVar32;
        dVar1 = (dVar1 - (dVar3 - (dVar3 - dVar1))) + ((double)fVar32 - (dVar3 - dVar1));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar3 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)*pfVar7 * (double)pfVar19[1] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)*pfVar20 * (double)pfVar19[2] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)*pfVar8 * (double)pfVar19[3] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)*pfVar9 * (double)pfVar19[4] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)*pfVar10 * (double)pfVar19[5] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)*pfVar11 * (double)pfVar19[6] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
        dVar3 = (double)pfVar11[(int)param_6] * (double)pfVar19[7] * 1.0;
        dVar2 = dVar3 + dVar1;
        dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
        bVar6 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar5 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar6 && bVar5)) - (ulong)(bVar6 && !bVar5))
        ;
        fVar32 = (float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
      }
      if (iVar31 == 0 && !bVar4) goto LAB_global_00000b00;
    }
    do {
      pfVar7 = pfVar25 + (int)param_6;
      pfVar20 = (float *)((long)iVar30 * 4 + uVar24);
      pfVar19 = pfVar7 + (int)param_6;
      iVar31 = iVar31 + -4;
      uVar22 = (uVar24 & 0xffffffff) + 0x10;
      iVar28 = iVar28 + 4;
      uVar24 = CONCAT44((int)(uVar24 >> 0x20) + (uint)(uVar22 >> 0x20 != 0),(int)uVar22);
      dVar1 = (double)*pfVar25 * (double)*pfVar20 * 1.0;
      dVar3 = dVar1 + (double)fVar32;
      dVar1 = (dVar1 - (dVar3 - (dVar3 - dVar1))) + ((double)fVar32 - (dVar3 - dVar1));
      bVar4 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar32 = (float)(double)(((long)dVar3 + (ulong)(bVar4 && bVar6)) - (ulong)(bVar4 && !bVar6));
      dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
      dVar3 = (double)*pfVar7 * (double)pfVar20[1] * 1.0;
      dVar2 = dVar3 + dVar1;
      dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
      bVar4 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
      fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar4 && bVar6)) - (ulong)(bVar4 && !bVar6));
      pfVar25 = pfVar19 + (int)param_6 + (int)param_6;
      dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
      dVar3 = (double)*pfVar19 * (double)pfVar20[2] * 1.0;
      dVar2 = dVar3 + dVar1;
      dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
      bVar4 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
      fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar4 && bVar6)) - (ulong)(bVar4 && !bVar6));
      dVar1 = (double)(float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
      dVar3 = (double)pfVar19[(int)param_6] * (double)pfVar20[3] * 1.0;
      dVar2 = dVar3 + dVar1;
      dVar1 = (dVar3 - (dVar2 - (dVar2 - dVar3))) + (dVar1 - (dVar2 - dVar3));
      bVar4 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
      fVar32 = (float)(double)(((long)dVar2 + (ulong)(bVar4 && bVar6)) - (ulong)(bVar4 && !bVar6));
      fVar32 = (float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
    } while (iVar31 != 0);
  }
LAB_global_00000b00:
  if (uVar29 != 0) {
    uVar24 = (long)(iVar30 + iVar28) * 4 + param_0;
    pfVar25 = (float *)((long)(int)(iVar28 * param_6 + iVar23) * 4 + param_2);
    uVar22 = uVar24;
    do {
      uVar26 = (undefined4)uVar22;
      iVar28 = (int)(uVar24 >> 0x20);
      fVar27 = *pfVar25;
      uVar29 = uVar29 - 1;
      uVar22 = (uVar22 & 0xffffffff) + 4;
      pfVar25 = pfVar25 + (int)param_6;
      uVar24 = (ulong)(iVar28 + (uint)(uVar22 >> 0x20 != 0)) << 0x20;
      dVar1 = (double)fVar27 * (double)*(float *)CONCAT44(iVar28,uVar26) * 1.0;
      dVar3 = dVar1 + (double)fVar32;
      dVar1 = (dVar1 - (dVar3 - (dVar3 - dVar1))) + ((double)fVar32 - (dVar3 - dVar1));
      bVar4 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar6 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar32 = (float)(double)(((long)dVar3 + (ulong)(bVar4 && bVar6)) - (ulong)(bVar4 && !bVar6));
      fVar32 = (float)((uint)!NAN(fVar32) * (int)fVar32 + (uint)NAN(fVar32) * 0x7fffffff);
    } while (uVar29 != 0);
  }
LAB_global_00000c20:
  *(float *)((long)(iVar23 + iVar30) * 4 + param_4) = fVar32;
  return;
}

