// program: simple_add_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === simple_add ===

/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x000000e0) */
/* WARNING: Removing unreachable block (global,0x000000c0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* simple_add(float*, float*, float*, int) */
void simple_add(void)
{
  double dVar1;
  double dVar2;
  double dVar3;
  bool bVar4;
  bool bVar5;
  float fVar6;
  int iVar7;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar7 = _UNK_constmem_00000000 * in_blockIdx_x + in_threadIdx_x;
  if (iVar7 < param_6) {
    dVar1 = (double)*(float *)((long)iVar7 * 4 + param_0);
    dVar2 = (double)*(float *)((long)iVar7 * 4 + param_2) * 1.0 * 1.0;
    dVar3 = dVar2 + dVar1;
    dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
    bVar4 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
    bVar5 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
    fVar6 = (float)(double)(((long)dVar3 + (ulong)(bVar4 && bVar5)) - (ulong)(bVar4 && !bVar5));
    *(uint *)((long)iVar7 * 4 + param_4) =
         (uint)!NAN(fVar6) * (int)fVar6 + (uint)NAN(fVar6) * 0x7fffffff;
    return;
  }
  return;
}

