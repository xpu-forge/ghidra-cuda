// program: fp64_math_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 4

// === fp64_math ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Removing unreachable block (global,0x00000360) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* fp64_math(double const*, double*, int) */
void fp64_math(void)
{
  float *pfVar1;
  int iVar2;
  float fVar3;
  float fVar4;
  float fVar5;
  int iVar6;
  int in_R5;
  float fVar7;
  float fVar8;
  int in_R10;
  float fVar9;
  int iVar10;
  float in_R23;
  uint uVar11;
  float in_threadIdx_x;
  int in_blockIdx_x;
  uVar11 = 0;
  iVar10 = in_blockIdx_x * (int)_UNK_constmem_00000000 + (int)in_threadIdx_x;
  if (param_4 <= iVar10) {
    return;
  }
  pfVar1 = (float *)((long)iVar10 * (long)(int)in_threadIdx_x + (ulong)param_0);
  fVar7 = *pfVar1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  fVar3 = (float)((int)((ulong)pfVar1 >> 0x20) + (int)in_threadIdx_x * 2);
  fVar4 = fVar7 * _UNK_constmem_00000000 + fVar3 * fVar3;
  fVar8 = fVar7 * ((fVar4 * _UNK_constmem_00000000 + in_threadIdx_x) * fVar3 * fVar4 +
                  in_threadIdx_x);
  fVar4 = (float)(in_R5 + (int)in_threadIdx_x * 2);
  fVar8 = (fVar8 * fVar8 + in_threadIdx_x) * in_threadIdx_x + in_threadIdx_x;
  if ((int)in_threadIdx_x <= (int)fVar3) {
    fVar4 = in_threadIdx_x;
    in_R23 = in_threadIdx_x;
    in_threadIdx_x = (float)FUN_global_00001050();
    fVar8 = (float)(uVar11 * uVar11 + (int)in_threadIdx_x);
  }
  fVar9 = fVar7 + _UNK_constmem_00000000;
  fVar3 = (float)(uVar11 * in_R10 + (int)in_threadIdx_x);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  fVar8 = fVar7 * _UNK_constmem_00000000 + fVar8;
  fVar5 = fVar9 * _UNK_constmem_00000000 + fVar3;
  fVar3 = fVar3 * (fVar5 * fVar5 + in_threadIdx_x) + in_threadIdx_x;
  fVar3 = fVar3 * (fVar9 * _UNK_constmem_00000000 + fVar3) + in_threadIdx_x;
  fVar3 = fVar3 * (fVar9 * fVar8 * fVar3 + in_threadIdx_x) + in_threadIdx_x;
  iVar2 = FUN_global_00000a50();
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  fVar7 = fVar3 * DAT_constmem_00000008 + fVar7;
  iVar6 = (int)fVar4 + iVar2 * 2;
  if (iVar2 <= iVar6) {
    iVar2 = FUN_global_00001050(uVar11 * uVar11 + iVar2);
    in_R23 = (float)(uVar11 * uVar11 + iVar2);
  }
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  if ((float)((int)in_R23 + (int)fVar3 + iVar6) < fVar3) {
    iVar2 = FUN_global_000007d0((uint)in_R23 & uVar11 & uVar11);
  }
  fVar3 = (float)(uVar11 * (int)fVar7 + uVar11 * uVar11 + uVar11 * uVar11 + iVar2);
  *(float *)((long)iVar10 * (long)(int)fVar3 + (ulong)param_2) = fVar8 + fVar3;
  return;
}

// === FUN_global_000007d0 ===

/* WARNING: Removing unreachable block (global,0x00000860) */
/* WARNING: Removing unreachable block (global,0x00000880) */
/* WARNING: Removing unreachable block (global,0x00000870) */
/* WARNING: Removing unreachable block (global,0x00000950) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
void FUN_global_000007d0(void)
{
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  return;
}

// === FUN_global_00000a50 ===

/* WARNING: Removing unreachable block (global,0x00000ef0) */
/* WARNING: Removing unreachable block (global,0x00000f30) */
/* WARNING: Removing unreachable block (global,0x00000f60) */
/* WARNING: Removing unreachable block (global,0x00000f70) */
/* WARNING: Removing unreachable block (global,0x00000f80) */
/* WARNING: Removing unreachable block (global,0x00000f90) */
/* WARNING: Removing unreachable block (global,0x00000fa0) */
/* WARNING: Removing unreachable block (global,0x00000f20) */
/* WARNING: Removing unreachable block (global,0x00000ed0) */
/* WARNING: Removing unreachable block (global,0x00000ee0) */
/* WARNING: Removing unreachable block (global,0x00000fb0) */
/* WARNING: Removing unreachable block (global,0x00000e10) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
float FUN_global_00000a50(float param_1)
{
  float fVar1;
  float in_R17;
  float in_R19;
  float fVar2;
  int in_R254;
  fVar1 = param_1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  if (in_R19 < param_1) {
    fVar1 = 0.0;
  }
  fVar2 = fVar1;
  if (in_R17 < param_1) {
    fVar2 = 0.0;
  }
  if ((int)fVar2 <= in_R254) {
    fVar1 = (float)((((uint)in_R19 & (uint)param_1 & (uint)param_1) * _UNK_constmem_00000000 +
                    ((uint)param_1 & (uint)fVar1 & (uint)fVar1)) * _UNK_constmem_00000000 +
                   (int)param_1);
  }
  return fVar1;
}

// === FUN_global_00001050 ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
void FUN_global_00001050(void)
{
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  return;
}

