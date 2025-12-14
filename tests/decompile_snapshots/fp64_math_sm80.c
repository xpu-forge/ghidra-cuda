// program: fp64_math_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === fp64_math ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000020 */
/* WARNING: Removing unreachable block (global,0x00000360) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* fp64_math(double const*, double*, int) */
void fp64_math(undefined4 param_1,undefined4 param_2,float param_3)
{
  int iVar1;
  float fVar2;
  float fVar3;
  float fVar4;
  float fVar5;
  int iVar6;
  char cVar7;
  float in_threadIdx_x;
  int in_blockIdx_x;
  if (in_blockIdx_x * (int)_UNK_constmem_00000000 + (int)in_threadIdx_x < _UNK_constmem_00000170) {
    fVar3 = *(float *)(ulong)_UNK_constmem_00000160;
    BarrierSync(0x1a0);
    Nop();
    Nop();
    fVar2 = fVar3 * _UNK_constmem_00000000 + param_3 * param_3;
    fVar4 = fVar3 * ((fVar2 * _UNK_constmem_00000000 + 0.0) * param_3 * fVar2 + in_threadIdx_x);
    Nop();
    iVar6 = 0;
    BarrierSync(0);
    fVar5 = fVar3 + _UNK_constmem_00000000;
    BarrierSync(0x110);
    fVar2 = fVar5 * _UNK_constmem_00000000 + 0.0;
    fVar2 = (fVar2 * fVar2 + in_threadIdx_x) * 0.0 + in_threadIdx_x;
    fVar2 = fVar2 * (fVar5 * _UNK_constmem_00000000 + fVar2) + in_threadIdx_x;
    fVar3 = (fVar3 * _UNK_constmem_00000000 +
            (fVar4 * fVar4 + in_threadIdx_x) * in_threadIdx_x + in_threadIdx_x) * fVar2;
    fVar2 = fVar2 * (fVar5 * fVar3 + in_threadIdx_x) + in_threadIdx_x;
    cVar7 = '\0';
    Nop();
    iVar1 = (*(code *)0xa50)();
    BarrierSync(0);
    BarrierSync(0x180);
    Nop();
    Nop();
    Nop();
    if (cVar7 != '\0') {
      Nop();
      (*(code *)0x1050)(iVar6 * iVar6 + iVar1);
    }
    BarrierSync(0);
    Nop();
    BarrierSync(0x100);
    if (fVar3 < fVar2) {
      Nop();
      Nop();
      (*(code *)0x7d0)();
    }
    BarrierSync(0);
    Nop();
    return;
  }
  return;
}

