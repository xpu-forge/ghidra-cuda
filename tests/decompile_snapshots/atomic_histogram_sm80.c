// program: atomic_histogram_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === atomic_histogram ===

/* WARNING: Removing unreachable block (global,0x00000310) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x00000040) */
/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x000001a0) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x00000220) */
/* WARNING: Removing unreachable block (global,0x00000230) */
/* WARNING: Removing unreachable block (global,0x00000250) */
/* WARNING: Removing unreachable block (global,0x00000290) */
/* WARNING: Removing unreachable block (global,0x00000380) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(void)
{
  double dVar1;
  double dVar3;
  double dVar2;
  undefined1 auVar4 [16];
  bool bVar5;
  bool bVar6;
  int iVar7;
  int iVar8;
  undefined1 auVar9 [16];
  undefined1 auVar10 [16];
  undefined1 auVar11 [16];
  float fVar12;
  int *piVar13;
  uint uVar14;
  int iVar15;
  int iVar16;
  uint uVar17;
  uint uVar18;
  undefined4 uVar19;
  int iVar20;
  undefined4 uVar21;
  int in_SR_LANEID;
  int in_threadIdx_x;
  int in_blockIdx_x;
  undefined1 in_B0;
  iVar15 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_6 <= iVar15) {
    return;
  }
  iVar16 = *(int *)((long)iVar15 * 4 + param_0);
  uVar18 = (uint)(param_7 < 0) * -param_7 + (uint)(-1 < param_7) * param_7;
  uVar19 = VoteBallot(1);
  VoteAny(1);
  auVar4 = ZEXT116(1) * SEXT416((int)uVar18);
  bVar5 = auVar4 < (undefined1  [16])0x0;
  auVar4 = ZEXT116(!bVar5) * auVar4 + ZEXT116(bVar5) * -auVar4;
  bVar6 = -LZCOUNT(auVar4) + 0x7f < -0x7e;
  iVar20 = (uint)bVar6 * -0x95 + (uint)!bVar6 * (-LZCOUNT(auVar4) + 0x68);
  iVar7 = (uint)(0 < iVar20) * iVar20;
  iVar8 = iVar20 + 0x95;
  auVar9 = ZEXT416((uint)(iVar8 < 0xff && 0 < iVar8) * iVar8) * (undefined1  [16])0x800000 +
           ((auVar4 >> iVar7) << (uint)(0 >= iVar20) * -iVar20) +
           ZEXT116(auVar4 != (auVar4 >> iVar7) << iVar7 && !bVar5);
  auVar10 = ZEXT416(0xff) * (undefined1  [16])0x800000;
  bVar6 = 0xfe < iVar8 || auVar10 <= auVar9;
  iVar20 = UniformFindLeadingOne(uVar19);
  fVar12 = (float)((int)(1.0 / (float)((uint)(auVar4 != (undefined1  [16])0x0) *
                                       ((uint)(iVar8 < 0xff && auVar10 > auVar9) * auVar9._0_4_ +
                                        (uint)(bVar6 && !bVar5) * auVar10._0_4_ +
                                       (uint)(bVar6 && bVar5) * (auVar10._0_4_ + -1)) |
                                      (uint)bVar5 << 0x1f)) + 0xffffffe);
  dVar1 = (double)fVar12;
  dVar2 = (double)((ulong)(((uint)fVar12 & 0x7f800000) != 0) * (long)ABS(dVar1));
  dVar3 = (double)((ulong)(1.8446744073709552e+19 > dVar2) * (long)dVar2);
  auVar4._8_8_ = 0;
  auVar4._0_8_ = (long)(dVar3 - (double)((ulong)(9.223372036854776e+18 <= dVar3) *
                                        0x43e0000000000000));
  auVar4 = auVar4 + (ZEXT116(9.223372036854776e+18 <= dVar3) << 0x3f) +
           (ZEXT116(1.8446744073709552e+19 <= dVar2) << 0x40);
  auVar4 = ZEXT116((long)dVar1 >= 0) * auVar4 + ZEXT116((long)dVar1 < 0) * -auVar4;
  auVar9 = ZEXT116(1) * (undefined1  [16])0xffffffff;
  uVar14 = (uint)!NAN(dVar1) *
           ((uint)(ZEXT116(0) <= auVar4 && auVar9 >= auVar4) * auVar4._0_4_ +
           (uint)(auVar9 < auVar4) * auVar9._0_4_);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar17 = (uint)(iVar16 < 0) * -iVar16 + (uint)(-1 < iVar16) * iVar16;
  uVar19 = ReduxMax(iVar16,1);
  uVar17 = uVar18 * -(int)(((ulong)uVar14 * (ulong)(-uVar14 * uVar18) + ((ulong)uVar14 << 0x20) >>
                           0x20) * (ulong)uVar17 >> 0x20) + uVar17;
  if (uVar18 <= uVar17) {
    uVar17 = uVar17 - uVar18;
  }
  if (uVar18 <= uVar17) {
    uVar17 = uVar17 - uVar18;
  }
  if (iVar16 < 0) {
    uVar17 = -uVar17;
  }
  if (param_7 == 0) {
    uVar17 = 0xffffffff;
  }
  AtomicAdd((long)(int)uVar17 * 4 + param_2,1);
  if (in_SR_LANEID == iVar20) {
    AtomicMax(CONCAT44(param_5,param_4),uVar19);
  }
  if (1000 < iVar16) {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    auVar4 = ZEXT116(0);
    bVar5 = -LZCOUNT(auVar4) + -0x3b3 < -0xe;
    iVar20 = (uint)bVar5 * -0x18 + (uint)!bVar5 * (-LZCOUNT(auVar4) + -0x3bd);
    iVar7 = iVar20 + 0x432;
    iVar8 = (uint)(0 < iVar7) * iVar7;
    iVar20 = iVar20 + 0x18;
    bVar5 = 0x1e < iVar20;
    auVar9 = ZEXT416((uint)(!bVar5 && 0 < iVar20) * iVar20) * (undefined1  [16])0x400 +
             ZEXT116(iVar8 < 0x80 && (ZEXT116(0 < iVar7) << iVar8) >> 1 < auVar4);
    auVar10 = ZEXT116(0);
    bVar6 = -LZCOUNT(auVar10) + -0x3b3 < -0xe;
    iVar20 = (uint)bVar6 * -0x18 + (uint)!bVar6 * (-LZCOUNT(auVar10) + -0x3bd);
    iVar7 = iVar20 + 0x432;
    iVar8 = (uint)(0 < iVar7) * iVar7;
    iVar20 = iVar20 + 0x18;
    bVar6 = 0x1e < iVar20;
    auVar11 = ZEXT416((uint)(!bVar6 && 0 < iVar20) * iVar20) * (undefined1  [16])0x400 +
              ZEXT116(iVar8 < 0x80 && (ZEXT116(0 < iVar7) << iVar8) >> 1 < auVar10);
    piVar13 = (int *)((long)param_7 * 4 + param_2);
    iVar20 = *piVar13;
    bVar5 = iVar20 == CONCAT22((ushort)(auVar10 != (undefined1  [16])0x0) *
                               ((ushort)(!bVar6 && ZEXT216(0x7c00) > auVar11) * auVar11._0_2_ +
                               (ushort)(bVar6 || ZEXT216(0x7c00) <= auVar11) * 0x7c00),
                               (ushort)(auVar4 != (undefined1  [16])0x0) *
                               ((ushort)(!bVar5 && ZEXT216(0x7c00) > auVar9) * auVar9._0_2_ +
                               (ushort)(bVar5 || ZEXT216(0x7c00) <= auVar9) * 0x7c00));
    *piVar13 = (uint)bVar5 * iVar15 + (uint)!bVar5 * iVar20;
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar21 = ReduxMin(iVar16,1);
  uVar19 = VoteBallot(1);
  VoteAny(1);
  iVar20 = UniformFindLeadingOne(uVar19);
  AtomicExch((long)(param_7 + 1) * 4 + param_2,iVar15);
  if (in_SR_LANEID == iVar20) {
    AtomicMin((long)(param_7 + 2) * 4 + param_2,uVar21);
  }
  return;
}

