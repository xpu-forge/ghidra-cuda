// program: branch_heavy_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === branch_heavy ===

/* WARNING: Removing unreachable block (global,0x00000560) */
/* WARNING: Removing unreachable block (global,0x000004f0) */
/* WARNING: Removing unreachable block (global,0x000004b0) */
/* WARNING: Removing unreachable block (global,0x00000460) */
/* WARNING: Removing unreachable block (global,0x00000440) */
/* WARNING: Removing unreachable block (global,0x00000400) */
/* WARNING: Removing unreachable block (global,0x000003f0) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x000000f0) */
/* WARNING: Removing unreachable block (global,0x000000a0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x00000290) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x00000130) */
/* WARNING: Removing unreachable block (global,0x00000150) */
/* WARNING: Removing unreachable block (global,0x00000300) */
/* WARNING: Removing unreachable block (global,0x00000330) */
/* WARNING: Removing unreachable block (global,0x00000350) */
/* WARNING: Removing unreachable block (global,0x00000390) */
/* WARNING: Removing unreachable block (global,0x000003a0) */
/* WARNING: Removing unreachable block (global,0x00000450) */
/* WARNING: Removing unreachable block (global,0x00000510) */
/* WARNING: Removing unreachable block (global,0x00000540) */
/* WARNING: Removing unreachable block (global,0x000005b0) */
/* WARNING: Removing unreachable block (global,0x00000270) */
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
  uint uVar6;
  uint uVar7;
  uint uVar8;
  uint in_R9;
  int in_threadIdx_x;
  int in_blockIdx_x;
  undefined1 in_B0;
  uVar7 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_4 <= (int)uVar7) {
    return;
  }
  puVar1 = (uint *)((long)(int)uVar7 * 4 + param_0);
  uVar8 = *puVar1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar3 = uVar8 & 7;
  if (uVar3 < 4) {
    if (uVar3 == 1) {
      uVar3 = uVar8 + 0x2a;
      goto LAB_global_000002f0;
    }
    if (uVar3 == 2) {
      uVar3 = ~uVar8 & 0xff | uVar8 & 0xffffff00;
      goto LAB_global_000002f0;
    }
    if (uVar3 == 3) {
      uVar3 = (int)uVar8 >> 3;
      goto LAB_global_000002f0;
    }
  }
  else if (uVar3 < 6) {
    if (uVar3 == 4) {
      uVar3 = uVar8 * uVar8;
      goto LAB_global_000002f0;
    }
    if (uVar3 == 5) {
      uVar3 = uVar8 - 0x11;
      goto LAB_global_000002f0;
    }
  }
  else {
    if (uVar3 == 6) {
      uVar3 = ~uVar8;
      goto LAB_global_000002f0;
    }
    if (uVar3 == 7) {
      uVar3 = ~uVar8 & 0xdead | uVar8 & 0xffff2152 | uVar8 & 0xdead;
      goto LAB_global_000002f0;
    }
  }
  uVar3 = uVar8 * 2;
LAB_global_000002f0:
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  bVar2 = (int)uVar8 < 1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  uVar4 = (uint)puVar1;
  uVar6 = uVar7 & 1;
  if (bVar2) {
    uVar4 = (uint)((int)uVar8 < -100);
  }
  if (bVar2) {
    uVar6 = uVar8 << (uVar4 < 0x20) * uVar4 + (uint)(0x1f < uVar4) * 0x20;
  }
  if (bVar2) {
    iVar5 = uVar3 - uVar6;
  }
  else {
    bVar2 = (int)uVar8 < 0x65;
    if (bVar2) {
      uVar6 = uVar8 * 2;
    }
    if (0x32 < (int)uVar8 && bVar2) {
      uVar6 = uVar8 * 5;
    }
    if (bVar2) {
      iVar5 = uVar6 + uVar3;
    }
    else {
      if (1000 < (int)uVar8) {
        uVar6 = (uint)((ulong)uVar8 * 0x24924925 >> 0x20);
      }
      else {
        in_R9 = uVar8 & 0xffff;
      }
      if (1000 < (int)uVar8) {
        iVar5 = ((uVar8 - uVar6 >> 1) + uVar6 >> 2) + uVar3;
      }
      else {
        iVar5 = (in_R9 * 0xaaab >> 0x11) + uVar3;
      }
    }
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar3 = iVar5 - 1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  BarrierSync(in_B0);
  if ((uVar7 & 1) != 1) {
    uVar3 = iVar5 + 1;
  }
  if ((int)uVar3 < 0x2711) {
    uVar8 = 0;
    do {
      uVar3 = uVar3 * 2 + uVar8;
      bVar2 = uVar8 < 9;
      uVar8 = uVar8 + 1;
    } while (bVar2);
  }
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
  BarrierSync(in_B0);
  uVar8 = (uint)(500 < (int)uVar3);
  iVar5 = (int)((((ulong)uVar3 << 0x20) >> (uVar8 < 0x20) * uVar8 + (uint)(0x1f < uVar8) * 0x20) >>
               0x20);
  if ((int)uVar3 < 1) {
    iVar5 = -uVar3;
  }
  *(int *)(ulong)((int)(((long)(int)uVar7 & 0x3fffffffffffffffU) >> 0x1e) + (int)(param_2 >> 0x20) +
                 (uint)((ulong)(uVar7 * 4) + (param_2 & 0xffffffff) >> 0x20 != 0)) = iVar5;
  return;
}

