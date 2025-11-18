// program: branch_heavy_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === branch_heavy ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x00000200) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* branch_heavy(int const*, int*, int) */
void branch_heavy(void)
{
  uint *puVar1;
  uint uVar2;
  uint uVar3;
  uint uVar4;
  uint uVar5;
  uint uVar6;
  uint in_R6;
  uint in_R7;
  uint in_R10;
  int in_R16;
  uint in_R31;
  int in_R42;
  int in_R50;
  int in_R100;
  uint in_R173;
  uint in_R222;
  int in_R232;
  bool bVar7;
  int in_threadIdx_x;
  int in_blockIdx_x;
  uVar2 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_4 <= (int)uVar2) {
    return;
  }
  puVar1 = (uint *)((long)(int)uVar2 * (long)(int)uVar2 + (ulong)param_0);
  uVar5 = (uint)((ulong)puVar1 >> 0x20);
  uVar3 = (uint)puVar1;
  uVar6 = *puVar1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  uVar4 = uVar6 & in_R7 & uVar2;
  if ((int)uVar5 < (int)uVar4) {
    if ((int)uVar4 <= (int)uVar6) {
      uVar5 = uVar6 * uVar6 + uVar2;
      goto code_g0x000002e0;
    }
    if (uVar4 == in_R6) {
      uVar5 = 0;
      goto code_g0x000002e0;
    }
    if (uVar4 == in_R7) {
      uVar5 = uVar6 & in_R173 & in_R222;
      goto code_g0x000002e0;
    }
  }
  else {
    if (uVar4 == in_R10) {
      uVar5 = uVar6 + in_R42 + uVar2;
      goto code_g0x000002e0;
    }
    if (uVar4 == uVar3) {
      uVar5 = 0;
      goto code_g0x000002e0;
    }
    if (uVar4 == uVar5) {
      uVar5 = (uint)(((ulong)uVar2 << 0x20) >> (uVar5 & 0x1f));
      goto code_g0x000002e0;
    }
  }
  uVar5 = uVar6 * _UNK_constmem_00000000;
code_g0x000002e0:
  uVar4 = uVar2 & in_R10 & uVar2;
  if ((int)uVar6 < 1) {
    uVar3 = 0;
  }
  bVar7 = uVar4 != in_R10;
  if ((int)uVar6 < 1) {
    uVar5 = uVar5 * _UNK_constmem_00000000 + (int)(CONCAT44(uVar2,uVar6) >> (uVar3 & 0x1f));
  }
  else {
    if ((int)uVar6 <= in_R100) {
      uVar4 = uVar6 * _UNK_constmem_00000000;
    }
    if (in_R50 < (int)uVar6) {
      uVar4 = uVar6 * _UNK_constmem_00000000;
    }
    if ((int)uVar6 <= in_R100) {
      uVar5 = uVar4 * _UNK_constmem_00000000 + uVar5;
    }
    else if (in_R232 < (int)uVar6) {
      uVar5 = uVar6 * _UNK_constmem_00000000 +
              (int)((ulong)((long)(int)uVar6 * (long)DAT_constmem_00000124) >> 0x20) * 2 + uVar5;
    }
  }
  if (bVar7) {
    uVar5 = uVar5 + in_R10 + uVar2;
  }
  uVar3 = uVar2;
  if ((int)uVar5 <= in_R16) {
    do {
      uVar5 = uVar5 * _UNK_constmem_00000000 + uVar3;
      bVar7 = (int)uVar3 < (int)(((ulong)uVar2 << 0x20) >> (in_R31 & 0x1f));
      uVar3 = uVar3 + in_R10 + uVar2;
    } while (bVar7);
  }
  uVar3 = 0;
  if ((int)uVar5 < 1) {
    uVar3 = uVar2;
  }
  *(uint *)CONCAT44(uVar2 + param_3,uVar2 + param_2) = uVar3;
  return;
}

