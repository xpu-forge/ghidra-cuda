// program: saxpy_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === saxpy ===

/* WARNING: Removing unreachable block (global,0x000000e0) */
/* WARNING: Removing unreachable block (global,0x000000c0) */
/* WARNING: Removing unreachable block (global,0x00000060) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(void)
{
  float *pfVar1;
  double dVar2;
  double dVar3;
  double dVar4;
  bool bVar5;
  bool bVar6;
  float fVar7;
  int iVar8;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar8 = _UNK_constmem_00000000 * in_blockIdx_x + in_threadIdx_x;
  if (iVar8 < param_0) {
    pfVar1 = (float *)((long)iVar8 * 4 + param_4);
    dVar2 = (double)*pfVar1;
    dVar3 = (double)*(float *)((long)iVar8 * 4 + param_2) * (double)param_1 * 1.0;
    dVar4 = dVar3 + dVar2;
    dVar2 = (dVar3 - (dVar4 - (dVar4 - dVar3))) + (dVar2 - (dVar4 - dVar3));
    bVar5 = dVar2 != 0.0 && ((ulong)dVar4 & 1) == 0;
    bVar6 = -1 < (long)((ulong)dVar4 ^ (ulong)dVar2);
    fVar7 = (float)(double)(((long)dVar4 + (ulong)(bVar5 && bVar6)) - (ulong)(bVar5 && !bVar6));
    *pfVar1 = (float)((uint)!NAN(fVar7) * (int)fVar7 + (uint)NAN(fVar7) * 0x7fffffff);
    return;
  }
  return;
}

