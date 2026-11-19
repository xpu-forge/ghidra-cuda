// program: matmul_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === matmul ===

/* WARNING: Removing unreachable block (global,0x00000b40) */
/* WARNING: Removing unreachable block (global,0x00000ad0) */
/* WARNING: Removing unreachable block (global,0x00000ac0) */
/* WARNING: Removing unreachable block (global,0x00000ab0) */
/* WARNING: Removing unreachable block (global,0x00000a90) */
/* WARNING: Removing unreachable block (global,0x00000a40) */
/* WARNING: Removing unreachable block (global,0x000009f0) */
/* WARNING: Removing unreachable block (global,0x000009a0) */
/* WARNING: Removing unreachable block (global,0x00000920) */
/* WARNING: Removing unreachable block (global,0x00000910) */
/* WARNING: Removing unreachable block (global,0x00000900) */
/* WARNING: Removing unreachable block (global,0x000008f0) */
/* WARNING: Removing unreachable block (global,0x000008e0) */
/* WARNING: Removing unreachable block (global,0x000008d0) */
/* WARNING: Removing unreachable block (global,0x000008c0) */
/* WARNING: Removing unreachable block (global,0x000008b0) */
/* WARNING: Removing unreachable block (global,0x00000870) */
/* WARNING: Removing unreachable block (global,0x00000810) */
/* WARNING: Removing unreachable block (global,0x00000800) */
/* WARNING: Removing unreachable block (global,0x000007f0) */
/* WARNING: Removing unreachable block (global,0x000007e0) */
/* WARNING: Removing unreachable block (global,0x000007d0) */
/* WARNING: Removing unreachable block (global,0x000007b0) */
/* WARNING: Removing unreachable block (global,0x00000770) */
/* WARNING: Removing unreachable block (global,0x00000720) */
/* WARNING: Removing unreachable block (global,0x00000700) */
/* WARNING: Removing unreachable block (global,0x000006e0) */
/* WARNING: Removing unreachable block (global,0x000006d0) */
/* WARNING: Removing unreachable block (global,0x000006b0) */
/* WARNING: Removing unreachable block (global,0x00000630) */
/* WARNING: Removing unreachable block (global,0x00000600) */
/* WARNING: Removing unreachable block (global,0x000005e0) */
/* WARNING: Removing unreachable block (global,0x000005c0) */
/* WARNING: Removing unreachable block (global,0x000005b0) */
/* WARNING: Removing unreachable block (global,0x00000590) */
/* WARNING: Removing unreachable block (global,0x00000570) */
/* WARNING: Removing unreachable block (global,0x00000430) */
/* WARNING: Removing unreachable block (global,0x00000450) */
/* WARNING: Removing unreachable block (global,0x000002d0) */
/* WARNING: Removing unreachable block (global,0x00000340) */
/* WARNING: Removing unreachable block (global,0x00000410) */
/* WARNING: Removing unreachable block (global,0x00000290) */
/* WARNING: Removing unreachable block (global,0x000003a0) */
/* WARNING: Removing unreachable block (global,0x00000460) */
/* WARNING: Removing unreachable block (global,0x000004a0) */
/* WARNING: Removing unreachable block (global,0x000003e0) */
/* WARNING: Removing unreachable block (global,0x000002f0) */
/* WARNING: Removing unreachable block (global,0x00000420) */
/* WARNING: Removing unreachable block (global,0x00000370) */
/* WARNING: Removing unreachable block (global,0x00000330) */
/* WARNING: Removing unreachable block (global,0x00000480) */
/* WARNING: Removing unreachable block (global,0x00000440) */
/* WARNING: Removing unreachable block (global,0x00000400) */
/* WARNING: Removing unreachable block (global,0x000003c0) */
/* WARNING: Removing unreachable block (global,0x00000240) */
/* WARNING: Removing unreachable block (global,0x00000140) */
/* WARNING: Removing unreachable block (global,0x00000120) */
/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x000000b0) */
/* WARNING: Removing unreachable block (global,0x000000a0) */
/* WARNING: Removing unreachable block (global,0x00000030) */
/* WARNING: Removing unreachable block (global,0x00000180) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x00000310) */
/* WARNING: Removing unreachable block (global,0x00000490) */
/* WARNING: Removing unreachable block (global,0x00000640) */
/* WARNING: Removing unreachable block (global,0x00000690) */
/* WARNING: Removing unreachable block (global,0x00000930) */
/* WARNING: Removing unreachable block (global,0x00000b20) */
/* WARNING: Removing unreachable block (global,0x00000470) */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  double dVar1;
  double dVar2;
  double dVar3;
  bool bVar4;
  long lVar5;
  float *pfVar6;
  float *pfVar7;
  uint uVar8;
  float fVar9;
  float *pfVar10;
  float *pfVar11;
  float *pfVar12;
  float *pfVar13;
  bool bVar14;
  bool bVar15;
  int iVar16;
  long lVar17;
  float *pfVar18;
  float *pfVar19;
  undefined8 uVar20;
  ulong uVar21;
  ulong uVar22;
  undefined4 uVar23;
  ulong uVar24;
  ulong uVar25;
  float *pfVar26;
  uint uVar27;
  float fVar28;
  int in_R6;
  int iVar29;
  uint uVar30;
  float fVar31;
  float fVar32;
  float fVar33;
  float fVar34;
  float in_R14;
  float *pfVar35;
  float in_R17;
  uint uVar36;
  int iVar37;
  uint uVar38;
  float in_UR7;
  undefined4 in_UR12;
  undefined4 in_UR13;
  undefined4 in_UR14;
  undefined4 in_UR15;
  char in_P2;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  pfVar19 = (float *)CONCAT44(in_UR15,in_UR14);
  pfVar18 = (float *)CONCAT44(in_UR13,in_UR12);
  iVar37 = DAT_constmem_00000364 * in_blockIdx_y + in_threadIdx_y;
  fVar9 = (float)(DAT_constmem_00000360 * in_blockIdx_x + in_threadIdx_x);
  uVar20 = int_vimnmx(iVar37,fVar9,0);
  int_vimnmx_p(0,iVar37,fVar9,0);
  int_vimnmx_p(1,iVar37,fVar9,0);
  if ((int)DAT_constmem_00000398 <= (int)uVar20) {
    return;
  }
  uVar30 = 0;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  fVar34 = 0.0;
  pfVar26 = (float *)CONCAT44(in_threadIdx_x,(int)uVar20);
  uVar8 = iVar37 * DAT_constmem_00000398;
  if ((0x80U >> (7 < DAT_constmem_00000398) + 6 & 1) != 0) {
    iVar37 = -(DAT_constmem_00000398 & 0x7ffffff8);
    lVar17 = (long)(int)DAT_constmem_00000398 * 0x1c + DAT_constmem_00000388;
    uVar24 = (ulong)uVar8 * 4 +
             CONCAT44(DAT_constmem_00000380._4_4_,
                      CONCAT22(DAT_constmem_00000380._2_2_,
                               CONCAT11(DAT_constmem_00000380._1_1_,
                                        (undefined1)DAT_constmem_00000380)));
    pfVar18 = (float *)((long)(int)DAT_constmem_00000398 * 0x10 + DAT_constmem_00000388);
    uVar25 = (uVar24 & 0xffffffff) + 0x10;
    pfVar19 = (float *)((long)(int)DAT_constmem_00000398 * 0xc + DAT_constmem_00000388);
    uVar30 = 0;
    fVar34 = 0.0;
    pfVar26 = (float *)CONCAT44((int)(uVar24 >> 0x20) + (uint)(uVar25 >> 0x20 != 0),(int)uVar25);
    in_R14 = fVar9;
    do {
      in_UR7 = (float)((ulong)lVar17 >> 0x20);
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
      pfVar35 = pfVar26 + -4;
      pfVar7 = pfVar26 + -3;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
      in_R17 = pfVar26[-2];
      pfVar10 = pfVar26 + -1;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
      pfVar6 = (float *)((long)(int)in_R14 * 4 +
                        (long)(int)DAT_constmem_00000398 * 0x14 + DAT_constmem_00000388);
      in_R6 = (int)pfVar6;
      fVar33 = *pfVar26;
      lVar5 = (long)(int)in_R14;
      pfVar11 = pfVar26 + 1;
      pfVar12 = pfVar26 + 2;
      pfVar13 = pfVar26 + 3;
      iVar37 = iVar37 + 8;
      uVar30 = uVar30 + 8;
      uVar25 = ((ulong)pfVar26 & 0xffffffff) + 0x20;
      pfVar26 = (float *)CONCAT44((int)((ulong)pfVar26 >> 0x20) + (uint)(uVar25 >> 0x20 != 0),
                                  (int)uVar25);
      dVar1 = (double)*pfVar35 * (double)*(float *)((long)(int)in_R14 * 4 + DAT_constmem_00000388) *
              1.0;
      dVar2 = dVar1 + (double)fVar34;
      dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar34 - (dVar2 - dVar1));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar2 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*pfVar7 *
              (double)*(float *)((long)(int)in_R14 * 4 +
                                (long)(int)DAT_constmem_00000398 * 4 + DAT_constmem_00000388) * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)in_R17 *
              (double)*(float *)((long)(int)in_R14 * 4 +
                                (long)(int)DAT_constmem_00000398 * 8 + DAT_constmem_00000388) * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*pfVar10 * (double)pfVar19[(int)in_R14] * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)fVar33 * (double)pfVar18[(int)in_R14] * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*pfVar11 * (double)*pfVar6 * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*pfVar12 *
              (double)*(float *)((long)(int)in_R14 * 4 +
                                (long)(int)DAT_constmem_00000398 * 0x18 + DAT_constmem_00000388) *
              1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      in_R14 = (float)(DAT_constmem_00000398 * 8 + (int)in_R14);
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*pfVar13 * (double)*(float *)(lVar5 * 4 + lVar17) * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      fVar34 = (float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
    } while (iVar37 != 0);
  }
  if ((DAT_constmem_00000398 & 7) != 0) {
    uVar38 = DAT_constmem_00000398 & 3;
    if ((0x80U >> (3 < (DAT_constmem_00000398 & 7)) + 6 & 1) != 0) {
      iVar37 = (int)((ulong)uVar8 + (ulong)uVar30);
      uVar27 = uVar8 + uVar30;
      uVar24 = (ulong)(uint)(iVar37 * 4) +
               (ulong)CONCAT22(DAT_constmem_00000380._2_2_,
                               CONCAT11(DAT_constmem_00000380._1_1_,
                                        (undefined1)DAT_constmem_00000380));
      uVar23 = (undefined4)uVar24;
      uVar25 = (ulong)DAT_constmem_00000398 + (ulong)DAT_constmem_00000398;
      iVar37 = (int)(((ulong)CONCAT14((ulong)uVar8 + (ulong)uVar30 >> 0x20 != 0,iVar37) << 2) >>
                    0x20) + (int)DAT_constmem_00000380._4_4_ + (uint)(uVar24 >> 0x20 != 0);
      iVar16 = ((int)DAT_constmem_00000398 >> 0x1f) * 2 + (uint)(uVar25 >> 0x20 != 0);
      uVar24 = (uVar25 & 0xffffffff) + (ulong)DAT_constmem_00000398;
      in_UR7 = (float)uVar24;
      pfVar6 = (float *)((long)(int)(uVar30 * DAT_constmem_00000398 + (int)fVar9) * 4 +
                        DAT_constmem_00000388);
      in_R6 = (int)pfVar6;
      iVar29 = (int)((ulong)pfVar6 >> 0x20);
      uVar21 = (ulong)(uint)((int)uVar25 * 4) + ((ulong)pfVar6 & 0xffffffff);
      uVar22 = (ulong)(uint)((int)in_UR7 * 4) + ((ulong)pfVar6 & 0xffffffff);
      in_R14 = pfVar6[(int)DAT_constmem_00000398];
      in_R17 = *(float *)(CONCAT44(iVar37,uVar23) + 0xc);
      pfVar26 = (float *)CONCAT44(iVar37,uVar23);
      uVar30 = uVar30 + 4;
      dVar1 = (double)*(float *)((ulong)uVar27 * 4 +
                                CONCAT44(DAT_constmem_00000380._4_4_,
                                         CONCAT22(DAT_constmem_00000380._2_2_,
                                                  CONCAT11(DAT_constmem_00000380._1_1_,
                                                           (undefined1)DAT_constmem_00000380)))) *
              (double)*pfVar6 * 1.0;
      dVar2 = dVar1 + (double)fVar34;
      dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar34 - (dVar2 - dVar1));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar2 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*(float *)(CONCAT44(iVar37,uVar23) + 4) * (double)in_R14 * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)*(float *)(CONCAT44(iVar37,uVar23) + 8) *
              (double)*(float *)CONCAT44((int)((ulong)(CONCAT44(iVar16,(int)uVar25) << 2) >> 0x20) +
                                         iVar29 + (uint)(uVar21 >> 0x20 != 0),(int)uVar21) * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      dVar2 = (double)in_R17 *
              (double)*(float *)CONCAT44((int)((ulong)(CONCAT44(((int)DAT_constmem_00000398 >> 0x1f)
                                                                + iVar16 +
                                                                (uint)(uVar24 >> 0x20 != 0),in_UR7)
                                                      << 2) >> 0x20) + iVar29 +
                                         (uint)(uVar22 >> 0x20 != 0),(int)uVar22) * 1.0;
      dVar3 = dVar2 + dVar1;
      dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
      bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
      bVar15 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
      fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar15)) -
                              (ulong)(bVar14 && !bVar15));
      fVar34 = (float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
    }
    uVar27 = (uint)((ulong)pfVar26 >> 0x20);
    if (uVar38 != 0) {
      bVar14 = (0x80U >> (uVar38 != 1) + 6 & 1) == 0;
      uVar23 = CONCAT22(DAT_constmem_00000380._2_2_,
                        CONCAT11(DAT_constmem_00000380._1_1_,(undefined1)DAT_constmem_00000380));
      pfVar6 = (float *)CONCAT44(DAT_constmem_00000380._4_4_,uVar23);
      pfVar35 = (float *)CONCAT44(DAT_constmem_00000398,in_R14);
      bVar15 = (0x80U >> ((DAT_constmem_00000398 & 1) != 1) + 6 & 1) != 0;
      if (bVar15) {
        uVar38 = CONCAT22(DAT_constmem_00000380._2_2_,
                          CONCAT11(DAT_constmem_00000380._1_1_,(undefined1)DAT_constmem_00000380));
        in_UR7 = DAT_constmem_00000380._4_4_;
      }
      if (bVar14) {
        pfVar18 = (float *)CONCAT44(DAT_constmem_00000380._4_4_,
                                    CONCAT22(DAT_constmem_00000380._2_2_,
                                             CONCAT11(DAT_constmem_00000380._1_1_,
                                                      (undefined1)DAT_constmem_00000380)));
        pfVar19 = (float *)DAT_constmem_00000388;
      }
      else {
        uVar27 = uVar8 + uVar30;
        pfVar26 = (float *)CONCAT44(uVar27,(int)pfVar26);
        in_R6 = (int)((ulong)uVar8 + (ulong)uVar30);
        in_P2 = (ulong)uVar8 + (ulong)uVar30 >> 0x20 != 0;
      }
      uVar36 = uVar30;
      if (bVar15) {
        uVar36 = uVar30 + 2;
      }
      iVar37 = (int)((ulong)pfVar26 >> 0x20);
      fVar33 = DAT_constmem_00000380._4_4_;
      if (!bVar14) {
        pfVar6 = (float *)((ulong)uVar27 * 4 + CONCAT44(DAT_constmem_00000380._4_4_,uVar23));
        fVar33 = (float)((ulong)pfVar6 >> 0x20);
        iVar37 = uVar30 * DAT_constmem_00000398 + (int)fVar9;
        pfVar26 = (float *)CONCAT44(iVar37,(int)pfVar26);
        uVar30 = (uint)(in_P2 != '\0');
      }
      if (!bVar15) {
        in_R17 = (float)(uVar8 + uVar36);
      }
      fVar28 = (float)DAT_constmem_00000388;
      if (!bVar14) {
        uVar25 = (ulong)(uint)(in_R6 * 4) + (ulong)uVar38;
        pfVar7 = (float *)((long)iVar37 * 4 + DAT_constmem_00000388);
        fVar33 = *pfVar6;
        pfVar26 = (float *)CONCAT44((int)((ulong)(CONCAT44(uVar30,in_R6) << 2) >> 0x20) +
                                    (int)in_UR7 + (uint)(uVar25 >> 0x20 != 0),(int)uVar25);
        pfVar35 = pfVar7 + (int)DAT_constmem_00000398;
        fVar28 = *pfVar7;
      }
      if (!bVar15) {
        uVar36 = uVar36 * DAT_constmem_00000398 + (int)fVar9;
        pfVar18 = pfVar18 + (uint)in_R17;
      }
      fVar31 = (float)((ulong)pfVar18 >> 0x20);
      if (!bVar14) {
        pfVar35 = (float *)(ulong)(uint)*pfVar35;
      }
      if (!bVar15) {
        pfVar19 = pfVar19 + (int)uVar36;
      }
      fVar32 = SUB84(pfVar19,0);
      if (!bVar14) {
        pfVar26 = (float *)(ulong)(uint)pfVar26[1];
      }
      if (!bVar15) {
        fVar31 = *pfVar18;
        fVar32 = *pfVar19;
      }
      if (!bVar14) {
        dVar1 = (double)fVar33 * (double)fVar28 * 1.0;
        dVar2 = dVar1 + (double)fVar34;
        dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar34 - (dVar2 - dVar1));
        bVar14 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar34 = (float)(double)(((long)dVar2 + (ulong)(bVar14 && bVar4)) -
                                (ulong)(bVar14 && !bVar4));
        dVar1 = (double)(float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
        dVar2 = (double)SUB84(pfVar26,0) * (double)SUB84(pfVar35,0) * 1.0;
        dVar3 = dVar2 + dVar1;
        dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
        bVar14 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
        bVar4 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
        fVar34 = (float)(double)(((long)dVar3 + (ulong)(bVar14 && bVar4)) -
                                (ulong)(bVar14 && !bVar4));
        fVar34 = (float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      }
      if (!bVar15) {
        dVar1 = (double)fVar31 * (double)fVar32 * 1.0;
        dVar2 = dVar1 + (double)fVar34;
        dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar34 - (dVar2 - dVar1));
        bVar14 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
        bVar15 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
        fVar34 = (float)(double)(((long)dVar2 + (ulong)(bVar14 && bVar15)) -
                                (ulong)(bVar14 && !bVar15));
        fVar34 = (float)((uint)!NAN(fVar34) * (int)fVar34 + (uint)NAN(fVar34) * 0x7fffffff);
      }
    }
  }
  *(float *)((long)(int)((int)fVar9 + uVar8) * 4 + DAT_constmem_00000390) = fVar34;
  return;
}

