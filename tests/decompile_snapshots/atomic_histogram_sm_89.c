// program: atomic_histogram_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === atomic_histogram ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000010 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(void)
{
  int iVar1;
  undefined4 uVar2;
  char in_P1;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar1 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (iVar1 < _UNK_constmem_00000178) {
    uVar2 = *(undefined4 *)(ulong)_UNK_constmem_00000160;
    VoteAny(0);
    Nop();
    Nop();
    Nop();
    BarrierSync(0x1a0);
    Redux(uVar2);
    Nop();
    Nop();
    Nop();
    Nop();
    Nop();
    Nop();
    Nop();
    Nop();
    *(undefined4 *)(ulong)_UNK_constmem_00000168 = 0;
    if (in_P1 != '\0') {
      _atomic_histogram = 0;
    }
    if (_UNK_constmem_0000017c != 0) {
      Nop();
      AtomicCAS(_UNK_constmem_00000168,0,0);
    }
    BarrierSync(0);
    Redux(uVar2);
    VoteAny(0);
    Nop();
    Nop();
    Nop();
    AtomicExch(_UNK_constmem_00000168,iVar1);
    Nop();
    if (_UNK_constmem_0000017c != 0) {
      *(undefined4 *)(ulong)_UNK_constmem_00000168 = 0;
    }
    return;
  }
  return;
}

