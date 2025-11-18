// program: atomic_histogram_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === atomic_histogram ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000010 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(void)
{
  int iVar1;
  int iVar2;
  int iVar3;
  int in_R10;
  int in_R95;
  int in_R233;
  int iVar4;
  int in_SR_LANEID;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar4 = 0;
  iVar2 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_6 <= iVar2) {
    return;
  }
  iVar3 = *(int *)((long)iVar2 * (long)in_threadIdx_x + (ulong)param_0);
  VoteAny(in_threadIdx_x);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  Redux(iVar3);
  iVar1 = in_threadIdx_x * in_threadIdx_x + in_threadIdx_x;
  if (in_threadIdx_x <= iVar1) {
    iVar1 = iVar1 + in_threadIdx_x * 2;
  }
  if (in_threadIdx_x <= iVar1) {
    iVar1 = iVar1 * _UNK_constmem_00000000 + in_threadIdx_x;
  }
  if (iVar3 < 0) {
    iVar1 = iVar1 + in_threadIdx_x;
  }
  if (param_7 == 0) {
    iVar1 = 0;
  }
  *(int *)(ulong)(iVar1 * in_threadIdx_x + param_2) = in_threadIdx_x;
  if (in_SR_LANEID == in_threadIdx_x) {
    *(int *)(ulong)param_4 = in_threadIdx_x;
  }
  if (in_R233 <= iVar3) {
    iVar4 = AtomicCAS(in_threadIdx_x * in_R95 + param_2,in_threadIdx_x,in_threadIdx_x);
    iVar1 = in_threadIdx_x;
  }
  Redux(iVar3);
  VoteAny(in_threadIdx_x);
  iVar4 = iVar4 * in_threadIdx_x + in_R95;
  AtomicExch((iVar4 + in_R10 + in_threadIdx_x) * in_threadIdx_x + param_2,iVar2);
  if (in_SR_LANEID == in_threadIdx_x) {
    *(int *)((long)(iVar4 + iVar1 + in_threadIdx_x) * (long)in_threadIdx_x + (ulong)param_2 &
            0xffffffff) = in_threadIdx_x;
  }
  return;
}

