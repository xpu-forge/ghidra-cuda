// program: atomic_histogram_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === atomic_histogram ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000010 */
/* WARNING: Removing unreachable block (global,0x00000400) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(int *param_1)
{
  int iVar1;
  int iVar2;
  undefined4 uVar3;
  char in_P0;
  char in_P1;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar2 = in_blockIdx_x * *param_1 + in_threadIdx_x;
  Nop();
  if (in_P0 != '\0') {
    return;
  }
  iVar1 = *(int *)((long)iVar2 * (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000);
  VoteAny(iVar1);
  uVar3 = Hfma2(0,_UNK_constmem_00000000,iVar1);
  Nop();
  BarrierSync(0x1a0);
  Redux(iVar1);
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  *(undefined4 *)(ulong)_UNK_constmem_00000000 = uVar3;
  if (in_P1 != '\0') {
    *(int *)(ulong)_UNK_constmem_00000000 = iVar1;
  }
  Nop();
  AtomicCAS(_UNK_constmem_00000000 * _UNK_constmem_00000000 + _UNK_constmem_00000000,0,iVar1);
  DepBarrier();
  BarrierSync(0);
  Redux(iVar1);
  VoteAny(iVar1);
  Nop();
  Nop();
  AtomicExch((_UNK_constmem_00000000 + 1) * _UNK_constmem_00000000 + iVar1,iVar2);
  return;
}

