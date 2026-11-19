// program: saxpy_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === saxpy ===

/* WARNING: Removing unreachable block (global,0x00000040) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* saxpy(int, float, float*, float*) */
void saxpy(void)
{
  double dVar1;
  double dVar2;
  double dVar3;
  bool bVar4;
  bool bVar5;
  float fVar6;
  float *pfVar7;
  int iVar8;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar8 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (iVar8 < param_0) {
    pfVar7 = (float *)((long)iVar8 * 4 + param_4);
    dVar1 = (double)*pfVar7;
    dVar2 = (double)*(float *)((long)iVar8 * 4 + param_2) * (double)param_1 * 1.0;
    dVar3 = dVar2 + dVar1;
    dVar1 = (dVar2 - (dVar3 - (dVar3 - dVar2))) + (dVar1 - (dVar3 - dVar2));
    bVar4 = dVar1 != 0.0 && ((ulong)dVar3 & 1) == 0;
    bVar5 = -1 < (long)((ulong)dVar3 ^ (ulong)dVar1);
    fVar6 = (float)(double)(((long)dVar3 + (ulong)(bVar4 && bVar5)) - (ulong)(bVar4 && !bVar5));
    *pfVar7 = (float)((uint)!NAN(fVar6) * (int)fVar6 + (uint)NAN(fVar6) * 0x7fffffff);
    return;
  }
  return;
}

