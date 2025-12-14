// program: tiled_matmul_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === tiled_matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000018 */
/* WARNING: Instruction at (global,0x000000c4) overlaps instruction at (global,0x000000c0)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(undefined4 param_1)
{
  int iVar1;
  uint uVar2;
  uint uVar3;
  uint uVar4;
  int iVar5;
  undefined4 in_R26;
  undefined4 uVar6;
  char in_P0;
  char in_P1;
  int in_threadIdx_x;
  uint *in_threadIdx_y;
  int in_blockIdx_y;
  Hfma2(0,param_1,param_1);
  Nop();
  if (in_P0 == '\0') {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  iVar5 = ReadSpecialReg(in_threadIdx_y);
  iVar1 = _UNK_constmem_00000000 + 0xf;
  Nop();
  uVar3 = (int)in_threadIdx_y * 2 + iVar5 + iVar1 * 2;
  Nop();
  uVar6 = Hfma2(0,in_threadIdx_y,in_threadIdx_y);
  Nop();
  Nop();
  Nop();
  Nop();
  uVar4 = *in_threadIdx_y;
  if (in_P1 == '\0') {
    uVar4 = _UNK_constmem_00000000;
  }
  uVar2 = uVar3;
  if (in_P0 == '\0') {
    uVar2 = _UNK_constmem_00000000;
  }
  if (in_P1 == '\0') {
    in_R26 = *(undefined4 *)
              ((long)(int)((in_blockIdx_y + (int)in_threadIdx_y) * _UNK_constmem_00000000 +
                          (int)in_threadIdx_y) * (long)(int)_UNK_constmem_00000000 + (ulong)uVar4);
  }
  if (in_P0 == '\0') {
    uVar6 = *(undefined4 *)
             ((long)(int)((int)in_threadIdx_y * 2 +
                         (int)in_threadIdx_y * *in_threadIdx_y + iVar1 * 2) *
              (long)(int)_UNK_constmem_00000000 + (ulong)uVar2);
  }
  Nop();
  Nop();
  Nop();
  *(undefined4 *)((int)in_threadIdx_y + in_threadIdx_x * _UNK_constmem_00000000 + iVar5 + iVar1) =
       in_R26;
  *(undefined4 *)(in_threadIdx_x + uVar3) = uVar6;
  BarrierSync(in_threadIdx_y + 4);
  BarrierSync(in_threadIdx_y + 4);
  if (in_P0 == '\0') {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  Nop();
  Nop();
  if (in_P0 != '\0') {
    return;
  }
  Nop();
  return;
}

