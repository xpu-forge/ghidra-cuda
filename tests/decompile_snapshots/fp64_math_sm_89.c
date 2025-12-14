// program: fp64_math_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === fp64_math ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000020 */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* fp64_math(double const*, double*, int) */
void fp64_math(undefined4 param_1,undefined4 param_2,float param_3)
{
  float fVar1;
  float fVar2;
  float fVar3;
  float fVar4;
  float in_R11;
  float fVar5;
  char cVar6;
  int in_threadIdx_x;
  int in_blockIdx_x;
  fVar1 = (float)(in_blockIdx_x * (int)_UNK_constmem_00000000 + in_threadIdx_x);
  if (_UNK_constmem_00000170 <= (int)fVar1) {
    return;
  }
  fVar3 = *(float *)(ulong)_UNK_constmem_00000160;
  BarrierSync(400);
  Nop();
  Nop();
  fVar2 = fVar3 * _UNK_constmem_00000000 + param_3 * param_3;
  fVar5 = fVar3 * ((fVar2 * _UNK_constmem_00000000 + 0.0) * param_3 * fVar2 + fVar1);
  Nop();
  BarrierSync(0);
  fVar4 = fVar3 + _UNK_constmem_00000000;
  BarrierSync(0x110);
  fVar2 = fVar4 * _UNK_constmem_00000000 + 0.0;
  fVar2 = (fVar2 * fVar2 + fVar1) * 0.0 + fVar1;
  fVar2 = fVar2 * (fVar4 * _UNK_constmem_00000000 + fVar2) + fVar1;
  fVar2 = fVar2 * (fVar4 * (fVar3 * _UNK_constmem_00000000 + (fVar5 * fVar5 + fVar1) * fVar1 + fVar1
                           ) * fVar2 + fVar1) + fVar1;
  cVar6 = fVar1 < in_R11 * 0.0 + fVar1;
  if (!(bool)cVar6) {
    Nop();
    (*(code *)0xa50)();
  }
  BarrierSync(0);
  BarrierSync(0x1a0);
  Nop();
  Nop();
  Nop();
  if (cVar6 != '\0') {
    Nop();
    (*(code *)0x1030)();
  }
  BarrierSync(0);
  Nop();
  BarrierSync(0xe0);
  if (fVar4 < fVar2) {
    Nop();
    Nop();
    (*(code *)0x7c0)();
  }
  BarrierSync(0);
  Nop();
  return;
}

