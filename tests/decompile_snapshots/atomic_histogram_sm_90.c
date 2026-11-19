// program: atomic_histogram_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === atomic_histogram ===

/* WARNING: Removing unreachable block (global,0x000003d0) */
/* WARNING: Removing unreachable block (global,0x000003c0) */
/* WARNING: Removing unreachable block (global,0x000003b0) */
/* WARNING: Removing unreachable block (global,0x00000330) */
/* WARNING: Removing unreachable block (global,0x00000310) */
/* WARNING: Removing unreachable block (global,0x000002d0) */
/* WARNING: Removing unreachable block (global,0x00000290) */
/* WARNING: Removing unreachable block (global,0x00000260) */
/* WARNING: Removing unreachable block (global,0x00000250) */
/* WARNING: Removing unreachable block (global,0x00000230) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x00000190) */
/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x000000b0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Removing unreachable block (global,0x00000140) */
/* WARNING: Removing unreachable block (global,0x000002c0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(void)
{
  int *piVar1;
  double dVar2;
  double dVar4;
  double dVar3;
  undefined1 auVar5 [16];
  bool bVar6;
  bool bVar7;
  int iVar8;
  int iVar9;
  undefined1 auVar10 [16];
  undefined1 auVar11 [16];
  uint uVar12;
  uint uVar13;
  uint uVar14;
  uint uVar15;
  int iVar16;
  float fVar17;
  undefined4 uVar18;
  int iVar19;
  int iVar20;
  undefined4 uVar21;
  int in_SR_LANEID;
  int in_threadIdx_x;
  int in_blockIdx_x;
  undefined1 in_B0;
  iVar16 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_6 <= iVar16) {
    return;
  }
  uVar14 = *(uint *)((long)iVar16 * 4 + param_0);
  uVar18 = VoteBallot(1);
  VoteAny(1);
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  uVar12 = param_7;
  if ((int)param_7 < 0) {
    uVar12 = -param_7;
  }
  iVar19 = UniformFindLeadingOne(uVar18);
  auVar5 = ZEXT116(1) * SEXT416((int)uVar12);
  bVar6 = auVar5 < (undefined1  [16])0x0;
  auVar5 = ZEXT116(!bVar6) * auVar5 + ZEXT116(bVar6) * -auVar5;
  bVar7 = -LZCOUNT(auVar5) + 0x7f < -0x7e;
  iVar20 = (uint)bVar7 * -0x95 + (uint)!bVar7 * (-LZCOUNT(auVar5) + 0x68);
  iVar8 = (uint)(0 < iVar20) * iVar20;
  iVar9 = iVar20 + 0x95;
  auVar10 = ZEXT416((uint)(iVar9 < 0xff && 0 < iVar9) * iVar9) * (undefined1  [16])0x800000 +
            ((auVar5 >> iVar8) << (uint)(0 >= iVar20) * -iVar20) +
            ZEXT116(auVar5 != (auVar5 >> iVar8) << iVar8 && !bVar6);
  auVar11 = ZEXT416(0xff) * (undefined1  [16])0x800000;
  bVar7 = 0xfe < iVar9 || auVar11 <= auVar10;
  fVar17 = (float)((int)(1.0 / (float)((uint)(auVar5 != (undefined1  [16])0x0) *
                                       ((uint)(iVar9 < 0xff && auVar11 > auVar10) * auVar10._0_4_ +
                                        (uint)(bVar7 && !bVar6) * auVar11._0_4_ +
                                       (uint)(bVar7 && bVar6) * (auVar11._0_4_ + -1)) |
                                      (uint)bVar6 << 0x1f)) + 0xffffffe);
  dVar2 = (double)fVar17;
  dVar3 = (double)((ulong)(((uint)fVar17 & 0x7f800000) != 0) * (long)ABS(dVar2));
  dVar4 = (double)((ulong)(1.8446744073709552e+19 > dVar3) * (long)dVar3);
  auVar5._8_8_ = 0;
  auVar5._0_8_ = (long)(dVar4 - (double)((ulong)(9.223372036854776e+18 <= dVar4) *
                                        0x43e0000000000000));
  auVar5 = auVar5 + (ZEXT116(9.223372036854776e+18 <= dVar4) << 0x3f) +
           (ZEXT116(1.8446744073709552e+19 <= dVar3) << 0x40);
  auVar5 = ZEXT116((long)dVar2 >= 0) * auVar5 + ZEXT116((long)dVar2 < 0) * -auVar5;
  auVar10 = ZEXT116(1) * (undefined1  [16])0xffffffff;
  uVar13 = (uint)!NAN(dVar2) *
           ((uint)(ZEXT116(0) <= auVar5 && auVar10 >= auVar5) * auVar5._0_4_ +
           (uint)(auVar10 < auVar5) * auVar10._0_4_);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar15 = uVar14;
  if ((int)uVar14 < 0) {
    uVar15 = -uVar14;
  }
  uVar18 = ReduxMax(uVar14,1);
  uVar15 = uVar12 * -(int)(((ulong)uVar13 * (ulong)(-uVar13 * uVar12) + ((ulong)uVar13 << 0x20) >>
                           0x20) * (ulong)uVar15 >> 0x20) + uVar15;
  if (uVar12 <= uVar15) {
    uVar15 = uVar15 - uVar12;
  }
  if (uVar12 <= uVar15) {
    uVar15 = uVar15 - uVar12;
  }
  if ((int)uVar14 < 0) {
    uVar15 = -uVar15;
  }
  if (param_7 == 0) {
    uVar15 = 0xffffffff;
  }
  AtomicAdd((long)(int)uVar15 * 4 + param_2,1);
  if (in_SR_LANEID == iVar19) {
    AtomicMax(param_4,uVar18);
  }
  if (1000 < (int)uVar14) {
    piVar1 = (int *)((long)(int)param_7 * 4 + param_2);
    iVar20 = *piVar1;
    *piVar1 = (uint)(iVar20 == 0) * iVar16 + (uint)(iVar20 != 0) * iVar20;
    DepBarrierLE(2,0);
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar21 = ReduxMin(uVar14,1);
  uVar18 = VoteBallot(1);
  VoteAny(1);
  iVar20 = UniformFindLeadingOne(uVar18);
  AtomicExch((long)(int)(param_7 + 1) * 4 + param_2,iVar16);
  if (in_SR_LANEID == iVar20) {
    AtomicMin((long)(int)(param_7 + 2) * 4 + param_2,uVar21);
  }
  return;
}

