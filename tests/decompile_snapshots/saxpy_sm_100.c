// program: saxpy_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === saxpy ===

/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x000000f0) */
/* WARNING: Removing unreachable block (global,0x000000d0) */
/* WARNING: Removing unreachable block (global,0x000000a0) */
/* WARNING: Removing unreachable block (global,0x00000090) */
/* WARNING: Removing unreachable block (global,0x00000030) */
/* WARNING: Removing unreachable block (global,0x00000060) */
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
  iVar8 = DAT_constmem_00000360 * in_blockIdx_x + in_threadIdx_x;
  if (iVar8 < DAT_constmem_00000380) {
    pfVar7 = (float *)((long)iVar8 * 4 + DAT_constmem_00000390);
    dVar1 = (double)*pfVar7;
    dVar2 = (double)*(float *)((long)iVar8 * 4 + DAT_constmem_00000388) *
            (double)DAT_constmem_00000384 * 1.0;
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

