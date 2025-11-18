// program: fp64_math_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 4

// === fp64_math ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* fp64_math(double const*, double*, int) */
void fp64_math(void)
{
  float *pfVar1;
  float fVar2;
  float fVar3;
  float fVar4;
  float fVar5;
  float fVar6;
  float fVar7;
  int in_R10;
  float in_R11;
  float in_R13;
  float in_R15;
  float fVar8;
  int in_threadIdx_x;
  int in_blockIdx_x;
  fVar8 = 0.0;
  fVar2 = (float)(in_blockIdx_x * (int)_UNK_constmem_00000000 + in_threadIdx_x);
  if ((int)fVar2 < param_4) {
    pfVar1 = (float *)((long)(int)fVar2 * (long)(int)fVar2 + (ulong)param_0);
    fVar6 = *pfVar1;
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
    fVar3 = (float)((int)((ulong)pfVar1 >> 0x20) + (int)fVar2 * 2);
    fVar4 = fVar6 * _UNK_constmem_00000000 + fVar3 * fVar3;
    fVar4 = fVar6 * ((fVar4 * _UNK_constmem_00000000 + fVar2) * fVar3 * fVar4 + fVar2);
    fVar4 = (fVar4 * fVar4 + fVar2) * fVar2 + fVar2;
    if ((int)fVar2 <= (int)fVar3) {
      in_R11 = fVar2;
      in_R13 = fVar2;
      in_R15 = fVar2;
      fVar2 = (float)FUN_global_00001030();
      fVar4 = (float)((int)fVar8 * (int)fVar8 + (int)fVar2);
    }
    fVar7 = fVar6 + _UNK_constmem_00000000;
    fVar3 = (float)((int)fVar8 * in_R10 + (int)fVar2);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
    fVar5 = fVar7 * _UNK_constmem_00000000 + fVar3;
    fVar3 = fVar3 * (fVar5 * fVar5 + fVar2) + fVar2;
    fVar6 = fVar6 * _UNK_constmem_00000000 + fVar4;
    fVar3 = fVar3 * (fVar7 * _UNK_constmem_00000000 + fVar3) + fVar2;
    fVar3 = fVar3 * (fVar7 * fVar6 * fVar3 + fVar2) + fVar2;
    if (fVar8 * in_R11 + fVar2 <= fVar2) {
      fVar2 = (float)FUN_global_00000a50();
    }
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
    if ((int)fVar2 <= (int)in_R13 + (int)fVar2 * 2) {
      fVar2 = (float)FUN_global_00001030();
      in_R15 = (float)((int)fVar8 * (int)fVar8 + (int)fVar2);
    }
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
    if ((float)((int)in_R15 + (int)fVar3 + (int)fVar4) < fVar3) {
      fVar2 = (float)FUN_global_000007c0();
    }
    *(float *)((long)(int)fVar2 *
               (long)((int)fVar8 * ((int)fVar8 * (int)fVar8 + (int)fVar2) + (int)fVar2) +
              (ulong)param_2) = fVar6 + fVar2;
    return;
  }
  return;
}

// === FUN_global_000007c0 ===

/* WARNING: Removing unreachable block (global,0x00000850) */
/* WARNING: Removing unreachable block (global,0x00000870) */
/* WARNING: Removing unreachable block (global,0x00000860) */
/* WARNING: Removing unreachable block (global,0x00000940) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
void FUN_global_000007c0(void)
{
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  return;
}

// === FUN_global_00000a50 ===

/* WARNING: Removing unreachable block (global,0x00000ed0) */
/* WARNING: Removing unreachable block (global,0x00000f10) */
/* WARNING: Removing unreachable block (global,0x00000f40) */
/* WARNING: Removing unreachable block (global,0x00000f50) */
/* WARNING: Removing unreachable block (global,0x00000f60) */
/* WARNING: Removing unreachable block (global,0x00000f70) */
/* WARNING: Removing unreachable block (global,0x00000f80) */
/* WARNING: Removing unreachable block (global,0x00000f00) */
/* WARNING: Removing unreachable block (global,0x00000eb0) */
/* WARNING: Removing unreachable block (global,0x00000ec0) */
/* WARNING: Removing unreachable block (global,0x00000f90) */
/* WARNING: Removing unreachable block (global,0x00000df0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
void FUN_global_00000a50(void)
{
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  return;
}

// === FUN_global_00001030 ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
void FUN_global_00001030(void)
{
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  return;
}

