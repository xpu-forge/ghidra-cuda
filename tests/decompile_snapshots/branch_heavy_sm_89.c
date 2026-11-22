// program: branch_heavy_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === branch_heavy ===

/* WARNING: Removing unreachable block (global,0x00000520) */
/* WARNING: Removing unreachable block (global,0x000004f0) */
/* WARNING: Removing unreachable block (global,0x00000380) */
/* WARNING: Removing unreachable block (global,0x00000370) */
/* WARNING: Removing unreachable block (global,0x00000330) */
/* WARNING: Removing unreachable block (global,0x00000310) */
/* WARNING: Removing unreachable block (global,0x000002e0) */
/* WARNING: Removing unreachable block (global,0x00000130) */
/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x000000f0) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x00000270) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Removing unreachable block (global,0x00000040) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x000003d0) */
/* WARNING: Removing unreachable block (global,0x00000490) */
/* WARNING: Removing unreachable block (global,0x000004d0) */
/* WARNING: Removing unreachable block (global,0x00000530) */
/* WARNING: Removing unreachable block (global,0x00000250) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* branch_heavy(int const*, int*, int) */
void branch_heavy(void)
{
  uint *puVar1;
  bool bVar2;
  uint uVar3;
  uint uVar4;
  int iVar5;
  ulong uVar6;
  uint uVar7;
  uint uVar8;
  uint in_R7;
  int in_threadIdx_x;
  int in_blockIdx_x;
  undefined1 in_B0;
  uVar3 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_4 <= (int)uVar3) {
    return;
  }
  puVar1 = (uint *)((long)(int)uVar3 * 4 + param_0);
  uVar8 = *puVar1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar7 = uVar8 & 7;
  if (uVar7 < 4) {
    if (uVar7 == 1) {
      uVar7 = uVar8 + 0x2a;
      goto LAB_global_000002d0;
    }
    if (uVar7 == 2) {
      uVar7 = ~uVar8 & 0xff | uVar8 & 0xffffff00;
      goto LAB_global_000002d0;
    }
    if (uVar7 == 3) {
      uVar7 = (int)uVar8 >> 3;
      goto LAB_global_000002d0;
    }
  }
  else if (uVar7 < 6) {
    if (uVar7 == 4) {
      uVar7 = uVar8 * uVar8;
      goto LAB_global_000002d0;
    }
    if (uVar7 == 5) {
      uVar7 = uVar8 - 0x11;
      goto LAB_global_000002d0;
    }
  }
  else {
    if (uVar7 == 6) {
      uVar7 = ~uVar8;
      goto LAB_global_000002d0;
    }
    if (uVar7 == 7) {
      uVar7 = ~uVar8 & 0xdead | uVar8 & 0xffff2152 | uVar8 & 0xdead;
      goto LAB_global_000002d0;
    }
  }
  uVar7 = uVar8 * 2;
LAB_global_000002d0:
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  bVar2 = (int)uVar8 < 1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar6 = CONCAT44(uVar3,(int)puVar1) & 0x1ffffffff;
  if (bVar2) {
    uVar6 = CONCAT44((int)(uVar6 >> 0x20),(uint)((int)uVar8 < -100));
  }
  uVar4 = (uint)uVar6;
  if (bVar2) {
    uVar6 = (ulong)(uVar8 << (uVar4 < 0x20) * uVar4 + (uint)(0x1f < uVar4) * 0x20) << 0x20;
  }
  iVar5 = (int)(uVar6 >> 0x20);
  if (bVar2) {
    iVar5 = uVar7 - iVar5;
  }
  else {
    bVar2 = (int)uVar8 < 0x65;
    if (bVar2) {
      iVar5 = uVar8 * 2;
    }
    if (0x32 < (int)uVar8 && bVar2) {
      iVar5 = uVar8 * 5;
    }
    if (bVar2) {
      iVar5 = iVar5 + uVar7;
    }
    else {
      if (1000 < (int)uVar8) {
        iVar5 = (int)((ulong)uVar8 * 0x24924925 >> 0x20);
      }
      else {
        in_R7 = uVar8 & 0xffff;
      }
      if (1000 < (int)uVar8) {
        iVar5 = (int)(((ulong)(uint)((int)(((ulong)(uVar8 - iVar5) << 0x1f) >> 0x20) + iVar5) <<
                      0x1e) >> 0x20) + uVar7;
      }
      else {
        iVar5 = (int)(((ulong)(in_R7 * 0xaaab) << 0xf) >> 0x20) + uVar7;
      }
    }
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar7 = iVar5 - 1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  if ((uVar3 & 1) != 1) {
    uVar7 = iVar5 + 1;
  }
  if ((int)uVar7 < 0x2711) {
    uVar8 = 0;
    do {
      uVar7 = uVar7 * 2 + uVar8;
      bVar2 = 8 < uVar8;
      uVar8 = uVar8 + 1;
      if (bVar2) break;
    } while ((int)uVar7 < 0x2711);
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar8 = (uint)(500 < (int)uVar7);
  uVar6 = (ulong)(uVar3 * 4) + (ulong)param_2;
  iVar5 = (int)((((ulong)uVar7 << 0x20) >> (uVar8 < 0x20) * uVar8 + (uint)(0x1f < uVar8) * 0x20) >>
               0x20);
  if ((int)uVar7 < 1) {
    iVar5 = -uVar7;
  }
  *(int *)CONCAT44((int)((ulong)((long)(int)uVar3 << 2) >> 0x20) + param_3 +
                   (uint)(uVar6 >> 0x20 != 0),(int)uVar6) = iVar5;
  return;
}

