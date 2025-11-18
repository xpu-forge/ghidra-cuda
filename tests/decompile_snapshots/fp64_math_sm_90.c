// program: fp64_math_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 2

// === fp64_math ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000010 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* fp64_math(double const*, double*, int) */
void fp64_math(undefined4 param_1)
{
  int *piVar1;
  float fVar2;
  int iVar3;
  uint *puVar4;
  puVar4 = (uint *)0x0;
  iVar3 = ReadSpecialReg(param_1);
  piVar1 = (int *)(_UNK_constmem_00000000 * iVar3 + _UNK_constmem_00000000);
  if (*piVar1 <= (int)piVar1) {
    return;
  }
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  (*(code *)&LAB_global_00000230_12)();
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  (*(code *)&LAB_global_000003b0_4)();
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  (*(code *)&LAB_global_00000580_8)();
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  fVar2 = (float)FUN_global_00000690();
  *(float *)((long)(int)fVar2 * (long)_UNK_constmem_00000000 + (ulong)*puVar4) =
       (float)((int)puVar4 * (int)puVar4 + (int)fVar2) + fVar2;
  return;
}

// === FUN_global_00000690 ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
void FUN_global_00000690(float param_1)
{
  *(float *)((long)(int)param_1 * (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000)
       = param_1 + param_1;
  return;
}

