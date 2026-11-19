// program: matmul_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === matmul ===

/* WARNING: Removing unreachable block (global,0x00000c70) */
/* WARNING: Removing unreachable block (global,0x00000c10) */
/* WARNING: Removing unreachable block (global,0x00000c00) */
/* WARNING: Removing unreachable block (global,0x00000ba0) */
/* WARNING: Removing unreachable block (global,0x00000b80) */
/* WARNING: Removing unreachable block (global,0x00000b20) */
/* WARNING: Removing unreachable block (global,0x000009e0) */
/* WARNING: Removing unreachable block (global,0x00000a80) */
/* WARNING: Removing unreachable block (global,0x000009d0) */
/* WARNING: Removing unreachable block (global,0x00000ae0) */
/* WARNING: Removing unreachable block (global,0x000009a0) */
/* WARNING: Removing unreachable block (global,0x00000970) */
/* WARNING: Removing unreachable block (global,0x00000940) */
/* WARNING: Removing unreachable block (global,0x000008a0) */
/* WARNING: Removing unreachable block (global,0x00000820) */
/* WARNING: Removing unreachable block (global,0x000007f0) */
/* WARNING: Removing unreachable block (global,0x000007c0) */
/* WARNING: Removing unreachable block (global,0x000007a0) */
/* WARNING: Removing unreachable block (global,0x00000770) */
/* WARNING: Removing unreachable block (global,0x00000750) */
/* WARNING: Removing unreachable block (global,0x00000730) */
/* WARNING: Removing unreachable block (global,0x000006f0) */
/* WARNING: Removing unreachable block (global,0x000002d0) */
/* WARNING: Removing unreachable block (global,0x00000370) */
/* WARNING: Removing unreachable block (global,0x00000430) */
/* WARNING: Removing unreachable block (global,0x00000550) */
/* WARNING: Removing unreachable block (global,0x000002b0) */
/* WARNING: Removing unreachable block (global,0x00000520) */
/* WARNING: Removing unreachable block (global,0x00000400) */
/* WARNING: Removing unreachable block (global,0x000006b0) */
/* WARNING: Removing unreachable block (global,0x00000470) */
/* WARNING: Removing unreachable block (global,0x000003b0) */
/* WARNING: Removing unreachable block (global,0x00000300) */
/* WARNING: Removing unreachable block (global,0x00000280) */
/* WARNING: Removing unreachable block (global,0x00000580) */
/* WARNING: Removing unreachable block (global,0x000004f0) */
/* WARNING: Removing unreachable block (global,0x000004b0) */
/* WARNING: Removing unreachable block (global,0x00000390) */
/* WARNING: Removing unreachable block (global,0x00000270) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x00000200) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x00000150) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x000000b0) */
/* WARNING: Removing unreachable block (global,0x00000090) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x00000230) */
/* WARNING: Removing unreachable block (global,0x000006d0) */
/* WARNING: Removing unreachable block (global,0x00000a10) */
/* WARNING: Removing unreachable block (global,0x000005e0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  float *pfVar1;
  float *pfVar2;
  float *pfVar3;
  float *pfVar4;
  float *pfVar5;
  float *pfVar6;
  float *pfVar7;
  double dVar8;
  double dVar9;
  double dVar10;
  bool bVar11;
  bool bVar12;
  bool bVar13;
  undefined8 uVar14;
  char cVar15;
  long lVar16;
  int iVar17;
  int iVar18;
  float fVar19;
  int iVar20;
  uint uVar21;
  float fVar22;
  float *pfVar23;
  float *pfVar24;
  float fVar25;
  int iVar26;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  fVar25 = 0.0;
  iVar17 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  iVar20 = in_blockIdx_y * DAT_constmem_00000004 + in_threadIdx_y;
  if ((int)param_6 <= iVar20 || (int)param_6 <= iVar17) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  iVar20 = iVar20 * param_6;
  fVar19 = 0.0;
  if ((int)param_6 < 1) goto LAB_global_00000c50;
  iVar26 = 0;
  if (2 < param_6 - 1) {
    iVar18 = param_6 - (param_6 & 3);
    pfVar24 = (float *)((long)iVar17 * 4 + param_2);
    iVar26 = 0;
    fVar25 = 0.0;
    lVar16 = param_0;
    if (0 < iVar18) {
      bVar11 = true;
      if (0xc < iVar18) {
        bVar11 = false;
        do {
          pfVar23 = (float *)((long)iVar20 * 4 + lVar16);
          pfVar7 = pfVar24 + (int)param_6;
          pfVar6 = pfVar7 + (int)param_6;
          pfVar1 = pfVar6 + (int)param_6;
          pfVar2 = pfVar1 + (int)param_6;
          pfVar3 = pfVar2 + (int)param_6;
          pfVar4 = pfVar3 + (int)param_6;
          pfVar5 = pfVar4 + (int)param_6;
          dVar8 = (double)*pfVar24 * (double)*pfVar23 * 1.0;
          dVar10 = dVar8 + (double)fVar25;
          dVar8 = (dVar8 - (dVar10 - (dVar10 - dVar8))) + ((double)fVar25 - (dVar10 - dVar8));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar10 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar10 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar10 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar24 = pfVar5 + (int)param_6;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar7 * (double)pfVar23[1] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar7 = pfVar24 + (int)param_6;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar6 * (double)pfVar23[2] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar6 = pfVar7 + (int)param_6;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar1 * (double)pfVar23[3] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar1 = pfVar6 + (int)param_6;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar2 * (double)pfVar23[4] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar2 = pfVar1 + (int)param_6;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar3 * (double)pfVar23[5] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar3 = pfVar2 + (int)param_6;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar4 * (double)pfVar23[6] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          pfVar4 = pfVar3 + (int)param_6;
          iVar18 = iVar18 + -0x10;
          uVar14 = int_uiadd3((int)lVar16,0x40,0);
          cVar15 = int_uiadd3_p((int)lVar16,0x40,0);
          iVar26 = iVar26 + 0x10;
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar5 * (double)pfVar23[7] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar24 * (double)pfVar23[8] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar7 * (double)pfVar23[9] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar6 * (double)pfVar23[10] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar1 * (double)pfVar23[0xb] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar2 * (double)pfVar23[0xc] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar3 * (double)pfVar23[0xd] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)*pfVar4 * (double)pfVar23[0xe] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff)
          ;
          dVar10 = (double)pfVar4[(int)param_6] * (double)pfVar23[0xf] * 1.0;
          dVar9 = dVar10 + dVar8;
          dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
          bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
          bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
          fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                  (ulong)(bVar13 && !bVar12));
          fVar25 = (float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
          pfVar24 = pfVar4 + (int)param_6 + (int)param_6;
          lVar16 = CONCAT44((int)((ulong)lVar16 >> 0x20) + (uint)(cVar15 != '\0'),(int)uVar14);
        } while (0xc < iVar18);
      }
      if (4 < iVar18) {
        pfVar23 = pfVar24 + (int)param_6;
        pfVar7 = pfVar23 + (int)param_6;
        pfVar6 = (float *)((long)iVar20 * 4 + lVar16);
        pfVar1 = pfVar7 + (int)param_6;
        pfVar2 = pfVar1 + (int)param_6;
        pfVar3 = pfVar2 + (int)param_6;
        pfVar4 = pfVar3 + (int)param_6;
        uVar14 = int_uiadd3((int)lVar16,0x20,0);
        cVar15 = int_uiadd3_p((int)lVar16,0x20,0);
        bVar11 = false;
        iVar18 = iVar18 + -8;
        iVar26 = iVar26 + 8;
        dVar8 = (double)*pfVar24 * (double)*pfVar6 * 1.0;
        dVar10 = dVar8 + (double)fVar25;
        dVar8 = (dVar8 - (dVar10 - (dVar10 - dVar8))) + ((double)fVar25 - (dVar10 - dVar8));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar10 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar10 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar10 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)*pfVar23 * (double)pfVar6[1] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)*pfVar7 * (double)pfVar6[2] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)*pfVar1 * (double)pfVar6[3] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)*pfVar2 * (double)pfVar6[4] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)*pfVar3 * (double)pfVar6[5] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        pfVar24 = pfVar4 + (int)param_6 + (int)param_6;
        lVar16 = CONCAT44((int)((ulong)lVar16 >> 0x20) + (uint)(cVar15 != '\0'),(int)uVar14);
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)*pfVar4 * (double)pfVar6[6] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
        dVar10 = (double)pfVar4[(int)param_6] * (double)pfVar6[7] * 1.0;
        dVar9 = dVar10 + dVar8;
        dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
        bVar13 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
        bVar12 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
        fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar13 && bVar12)) -
                                (ulong)(bVar13 && !bVar12));
        fVar25 = (float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
      }
      if (iVar18 == 0 && !bVar11) goto LAB_global_00000b20;
    }
    do {
      pfVar23 = pfVar24 + (int)param_6;
      pfVar7 = (float *)((long)iVar20 * 4 + lVar16);
      pfVar6 = pfVar23 + (int)param_6;
      iVar18 = iVar18 + -4;
      uVar14 = int_uiadd3((int)lVar16,0x10,0);
      cVar15 = int_uiadd3_p((int)lVar16,0x10,0);
      iVar26 = iVar26 + 4;
      dVar8 = (double)*pfVar24 * (double)*pfVar7 * 1.0;
      dVar10 = dVar8 + (double)fVar25;
      dVar8 = (dVar8 - (dVar10 - (dVar10 - dVar8))) + ((double)fVar25 - (dVar10 - dVar8));
      bVar11 = dVar8 != 0.0 && ((ulong)dVar10 & 1) == 0;
      bVar13 = -1 < (long)((ulong)dVar10 ^ (ulong)dVar8);
      fVar25 = (float)(double)(((long)dVar10 + (ulong)(bVar11 && bVar13)) -
                              (ulong)(bVar11 && !bVar13));
      dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
      dVar10 = (double)*pfVar23 * (double)pfVar7[1] * 1.0;
      dVar9 = dVar10 + dVar8;
      dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
      bVar11 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
      bVar13 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
      fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar11 && bVar13)) -
                              (ulong)(bVar11 && !bVar13));
      pfVar24 = pfVar6 + (int)param_6 + (int)param_6;
      lVar16 = CONCAT44((int)((ulong)lVar16 >> 0x20) + (uint)(cVar15 != '\0'),(int)uVar14);
      dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
      dVar10 = (double)*pfVar6 * (double)pfVar7[2] * 1.0;
      dVar9 = dVar10 + dVar8;
      dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
      bVar11 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
      bVar13 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
      fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar11 && bVar13)) -
                              (ulong)(bVar11 && !bVar13));
      dVar8 = (double)(float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
      dVar10 = (double)pfVar6[(int)param_6] * (double)pfVar7[3] * 1.0;
      dVar9 = dVar10 + dVar8;
      dVar8 = (dVar10 - (dVar9 - (dVar9 - dVar10))) + (dVar8 - (dVar9 - dVar10));
      bVar11 = dVar8 != 0.0 && ((ulong)dVar9 & 1) == 0;
      bVar13 = -1 < (long)((ulong)dVar9 ^ (ulong)dVar8);
      fVar25 = (float)(double)(((long)dVar9 + (ulong)(bVar11 && bVar13)) -
                              (ulong)(bVar11 && !bVar13));
      fVar25 = (float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
    } while (iVar18 != 0);
  }
LAB_global_00000b20:
  uVar21 = param_6 & 3;
  fVar19 = fVar25;
  if (uVar21 != 0) {
    pfVar24 = (float *)((long)(iVar20 + iVar26) * 4 + param_0);
    pfVar23 = (float *)((long)(int)(param_6 * iVar26 + iVar17) * 4 + param_2);
    do {
      fVar19 = *pfVar23;
      fVar22 = *pfVar24;
      uVar21 = uVar21 - 1;
      uVar14 = int_iadd3((int)pfVar24,4,0);
      cVar15 = int_iadd3_p((int)pfVar24,4,0);
      pfVar23 = pfVar23 + (int)param_6;
      pfVar24 = (float *)CONCAT44((int)((ulong)pfVar24 >> 0x20) + (uint)(cVar15 != '\0'),(int)uVar14
                                 );
      dVar8 = (double)fVar19 * (double)fVar22 * 1.0;
      dVar10 = dVar8 + (double)fVar25;
      dVar8 = (dVar8 - (dVar10 - (dVar10 - dVar8))) + ((double)fVar25 - (dVar10 - dVar8));
      bVar11 = dVar8 != 0.0 && ((ulong)dVar10 & 1) == 0;
      bVar13 = -1 < (long)((ulong)dVar10 ^ (ulong)dVar8);
      fVar25 = (float)(double)(((long)dVar10 + (ulong)(bVar11 && bVar13)) -
                              (ulong)(bVar11 && !bVar13));
      fVar25 = (float)((uint)!NAN(fVar25) * (int)fVar25 + (uint)NAN(fVar25) * 0x7fffffff);
      fVar19 = fVar25;
    } while (uVar21 != 0);
  }
LAB_global_00000c50:
  *(float *)((long)(iVar17 + iVar20) * 4 + param_4) = fVar19;
  return;
}

