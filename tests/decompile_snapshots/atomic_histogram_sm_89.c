// program: atomic_histogram_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === atomic_histogram ===

/* WARNING: Removing unreachable block (global,0x00000310) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x00000040) */
/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Removing unreachable block (global,0x00000200) */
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
  float fVar11;
  int *piVar12;
  uint uVar13;
  int iVar14;
  uint uVar15;
  int iVar16;
  uint uVar17;
  undefined4 uVar18;
  int iVar19;
  int iVar20;
  undefined4 uVar21;
  int in_SR_LANEID;
  int in_threadIdx_x;
  int in_blockIdx_x;
  undefined1 in_B0;
  iVar14 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_6 <= iVar14) {
    return;
  }
  iVar16 = *(int *)((long)iVar14 * 4 + param_0);
  uVar17 = (uint)(param_7 < 0) * -param_7 + (uint)(-1 < param_7) * param_7;
  uVar18 = VoteBallot(1);
  VoteAny(1);
  iVar19 = UniformFindLeadingOne(uVar18);
  auVar4 = ZEXT116(1) * SEXT416((int)uVar17);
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
  fVar11 = (float)((int)(1.0 / (float)((uint)(auVar4 != (undefined1  [16])0x0) *
                                       ((uint)(iVar8 < 0xff && auVar10 > auVar9) * auVar9._0_4_ +
                                        (uint)(bVar6 && !bVar5) * auVar10._0_4_ +
                                       (uint)(bVar6 && bVar5) * (auVar10._0_4_ + -1)) |
                                      (uint)bVar5 << 0x1f)) + 0xffffffe);
  dVar1 = (double)fVar11;
  dVar2 = (double)((ulong)(((uint)fVar11 & 0x7f800000) != 0) * (long)ABS(dVar1));
  dVar3 = (double)((ulong)(1.8446744073709552e+19 > dVar2) * (long)dVar2);
  auVar4._8_8_ = 0;
  auVar4._0_8_ = (long)(dVar3 - (double)((ulong)(9.223372036854776e+18 <= dVar3) *
                                        0x43e0000000000000));
  auVar4 = auVar4 + (ZEXT116(9.223372036854776e+18 <= dVar3) << 0x3f) +
           (ZEXT116(1.8446744073709552e+19 <= dVar2) << 0x40);
  auVar4 = ZEXT116((long)dVar1 >= 0) * auVar4 + ZEXT116((long)dVar1 < 0) * -auVar4;
  auVar9 = ZEXT116(1) * (undefined1  [16])0xffffffff;
  uVar13 = (uint)!NAN(dVar1) *
           ((uint)(ZEXT116(0) <= auVar4 && auVar9 >= auVar4) * auVar4._0_4_ +
           (uint)(auVar9 < auVar4) * auVar9._0_4_);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar15 = (uint)(iVar16 < 0) * -iVar16 + (uint)(-1 < iVar16) * iVar16;
  uVar18 = ReduxMax(iVar16,1);
  uVar15 = uVar17 * -(int)(((ulong)uVar13 * (ulong)(-uVar13 * uVar17) + ((ulong)uVar13 << 0x20) >>
                           0x20) * (ulong)uVar15 >> 0x20) + uVar15;
  if (uVar17 <= uVar15) {
    uVar15 = uVar15 - uVar17;
  }
  if (uVar17 <= uVar15) {
    uVar15 = uVar15 - uVar17;
  }
  if (iVar16 < 0) {
    uVar15 = -uVar15;
  }
  if (param_7 == 0) {
    uVar15 = 0xffffffff;
  }
  AtomicAdd((long)(int)uVar15 * 4 + param_2,1);
  if (in_SR_LANEID == iVar19) {
    AtomicMax(CONCAT44(param_5,param_4),uVar18);
  }
  if (1000 < iVar16) {
    piVar12 = (int *)((long)param_7 * 4 + param_2);
    iVar20 = *piVar12;
    *piVar12 = (uint)(iVar20 == 0) * iVar14 + (uint)(iVar20 != 0) * iVar20;
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar21 = ReduxMin(iVar16,1);
  uVar18 = VoteBallot(1);
  VoteAny(1);
  iVar20 = UniformFindLeadingOne(uVar18);
  AtomicExch((long)(param_7 + 1) * 4 + param_2,iVar14);
  if (in_SR_LANEID == iVar20) {
    AtomicMin((long)(param_7 + 2) * 4 + param_2,uVar21);
  }
  return;
}

