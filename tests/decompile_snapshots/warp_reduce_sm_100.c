// program: warp_reduce_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === warp_reduce ===

/* WARNING: Removing unreachable block (global,0x000002c0) */
/* WARNING: Removing unreachable block (global,0x00000240) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x000001c0) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x00000090) */
/* WARNING: Removing unreachable block (global,0x00000080) */
/* WARNING: Removing unreachable block (global,0x000001a0) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* warp_reduce(float*, float*, int) */
float warp_reduce(void)
{
  double dVar1;
  double dVar2;
  bool bVar3;
  bool bVar4;
  float *pfVar5;
  int iVar6;
  float fVar7;
  float fVar8;
  undefined4 uVar9;
  float fVar10;
  float fVar11;
  bool bVar12;
  char cVar13;
  uint in_threadIdx_x;
  int in_blockIdx_x;
  undefined1 in_B0;
  BarrierSync(in_B0);
  iVar6 = DAT_constmem_00000360 * in_blockIdx_x + in_threadIdx_x;
  fVar10 = 0.0;
  if (iVar6 < DAT_constmem_00000390) {
    fVar10 = *(float *)((long)iVar6 * 4 + DAT_constmem_00000380);
  }
  BarrierSync(in_B0);
                    /* WARP SHUFFLE DOWN: lane N receives from lane N+delta
                       WARP REDUCTION: sum across 5 shuffle steps (32 lanes) */
  fVar7 = (float)ShflSync(fVar10,0x10,0x1f);
  bVar12 = (bool)ShflPred(0x10);
  dVar1 = (double)fVar7 * 1.0 * 1.0;
  dVar2 = dVar1 + (double)fVar10;
  dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar10 - (dVar2 - dVar1));
  bVar3 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
  bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
  fVar10 = (float)(double)(((long)dVar2 + (ulong)(bVar3 && bVar4)) - (ulong)(bVar3 && !bVar4));
  fVar10 = (float)((uint)!NAN(fVar10) * (int)fVar10 + (uint)NAN(fVar10) * 0x7fffffff);
                    /* WARP SHUFFLE DOWN: lane N receives from lane N+delta */
  fVar7 = (float)ShflSync(fVar10,8,0x1f);
  ShflPred(8);
  dVar1 = (double)fVar10 * 1.0 * 1.0;
  dVar2 = dVar1 + (double)fVar7;
  dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar7 - (dVar2 - dVar1));
  bVar3 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
  bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
  fVar10 = (float)(double)(((long)dVar2 + (ulong)(bVar3 && bVar4)) - (ulong)(bVar3 && !bVar4));
  fVar7 = (float)((uint)!NAN(fVar10) * (int)fVar10 + (uint)NAN(fVar10) * 0x7fffffff);
                    /* WARP SHUFFLE DOWN: lane N receives from lane N+delta */
  fVar10 = (float)ShflSync(fVar7,4,0x1f);
  ShflPred(4);
  dVar1 = (double)fVar7 * 1.0 * 1.0;
  dVar2 = dVar1 + (double)fVar10;
  dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar10 - (dVar2 - dVar1));
  bVar3 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
  bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
  fVar10 = (float)(double)(((long)dVar2 + (ulong)(bVar3 && bVar4)) - (ulong)(bVar3 && !bVar4));
  fVar10 = (float)((uint)!NAN(fVar10) * (int)fVar10 + (uint)NAN(fVar10) * 0x7fffffff);
                    /* WARP SHUFFLE DOWN: lane N receives from lane N+delta */
  fVar8 = (float)ShflSync(fVar10,2,0x1f);
  ShflPred(2);
  dVar1 = (double)fVar10 * 1.0 * 1.0;
  dVar2 = dVar1 + (double)fVar8;
  dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar8 - (dVar2 - dVar1));
  bVar3 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
  bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
  fVar10 = (float)(double)(((long)dVar2 + (ulong)(bVar3 && bVar4)) - (ulong)(bVar3 && !bVar4));
  fVar8 = (float)((uint)!NAN(fVar10) * (int)fVar10 + (uint)NAN(fVar10) * 0x7fffffff);
                    /* WARP SHUFFLE DOWN: lane N receives from lane N+delta */
  fVar11 = (float)ShflSync(fVar8,1,0x1f);
  cVar13 = ShflPred(1);
  dVar1 = (double)fVar8 * 1.0 * 1.0;
  dVar2 = dVar1 + (double)fVar11;
  dVar1 = (dVar1 - (dVar2 - (dVar2 - dVar1))) + ((double)fVar11 - (dVar2 - dVar1));
  bVar3 = dVar1 != 0.0 && ((ulong)dVar2 & 1) == 0;
  bVar4 = -1 < (long)((ulong)dVar2 ^ (ulong)dVar1);
  fVar10 = (float)(double)(((long)dVar2 + (ulong)(bVar3 && bVar4)) - (ulong)(bVar3 && !bVar4));
  fVar10 = (float)((uint)!NAN(fVar10) * (int)fVar10 + (uint)NAN(fVar10) * 0x7fffffff);
  bVar3 = -fVar11 < fVar8 && cVar13 != '\0';
  uVar9 = warp_ballot(bVar3);
  warp_vote_any(bVar3);
  cVar13 = warp_vote_any(fVar10 != 0.0 && cVar13 != '\0');
  if ((in_threadIdx_x & 0x1f) != 0 || !bVar12) {
    return fVar7;
  }
  fVar7 = (float)((int)(((ulong)(uint)(iVar6 >> 0x1f) << 5) >> 0x20) + iVar6);
  pfVar5 = (float *)((long)((int)fVar7 >> 5) * 4 + DAT_constmem_00000388);
  *pfVar5 = fVar10;
  if (cVar13 == '\0') {
    return fVar7;
  }
  pfVar5[(int)(((ulong)(uint)(DAT_constmem_00000390 >> 0x1f) << 5) >> 0x20) + DAT_constmem_00000390
         >> 5] = (float)(uint)POPCOUNT(uVar9);
  return (float)POPCOUNT(uVar9);
}

