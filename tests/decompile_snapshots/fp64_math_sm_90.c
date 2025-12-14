// program: fp64_math_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === fp64_math ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000010 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* fp64_math(double const*, double*, int) */
void fp64_math(undefined4 param_1)
{
  float *pfVar1;
  uint *puVar2;
  float fVar3;
  int iVar4;
  float fVar5;
  float fVar6;
  char in_P0;
  iVar4 = ReadSpecialReg(param_1);
  puVar2 = (uint *)((int)_UNK_constmem_00000000 * iVar4 + (int)_UNK_constmem_00000000);
  Nop();
  if (in_P0 == '\0') {
    pfVar1 = (float *)((long)(int)puVar2 * (long)(int)_UNK_constmem_00000000 + (ulong)*puVar2);
    iVar4 = (int)((ulong)pfVar1 >> 0x20);
    fVar5 = *pfVar1;
    BarrierSync(0x180);
    fVar3 = (float)(iVar4 + -0x3500000);
    Nop();
    fVar6 = fVar5 * _UNK_constmem_00000000 + fVar3 * fVar3;
    fVar6 = fVar5 * ((fVar6 * _UNK_constmem_00000000 + 0.0) * fVar3 * fVar6 + (float)puVar2);
    Nop();
    Nop();
    (*(code *)0x23c)(puVar2,_UNK_constmem_00000000,fVar3,1.0 / (float)puVar2,fVar5,iVar4,
                     (fVar6 * fVar6 + (float)puVar2) * (float)puVar2 + (float)puVar2);
    BarrierSync(0);
    BarrierSync(0x110);
    Nop();
    (*(code *)0x3b4)();
    BarrierSync(0);
    BarrierSync(0x170);
    Nop();
    Nop();
    Nop();
    (*(code *)0x588)();
    BarrierSync(0);
    BarrierSync(0xc0);
    Nop();
    (*(code *)0x690)();
    BarrierSync(0);
    Nop();
    Nop();
    return;
  }
  return;
}

