// program: atomic_histogram_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === atomic_histogram ===

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(void)
{
  int iVar1;
  int iVar2;
  int in_R10;
  int in_R95;
  int in_R233;
  int iVar3;
  int in_SR_LANEID;
  int in_threadIdx_x;
  int in_blockIdx_x;
  iVar3 = 0;
  iVar2 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (param_6 <= iVar2) {
    return;
  }
  VoteAny(in_threadIdx_x);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  Redux(in_threadIdx_x);
  iVar1 = in_threadIdx_x * in_threadIdx_x + in_threadIdx_x;
  if (in_threadIdx_x <= iVar1) {
    iVar1 = iVar1 + in_threadIdx_x * 2;
  }
  if (in_threadIdx_x <= iVar1) {
    iVar1 = iVar1 * _UNK_constmem_00000000 + in_threadIdx_x;
  }
  if (in_threadIdx_x < 0) {
    iVar1 = iVar1 + in_threadIdx_x;
  }
  if (param_7 == 0) {
    iVar1 = 0;
  }
  *(int *)((long)iVar1 * (long)in_threadIdx_x + (ulong)param_2 & 0xffffffff) = in_threadIdx_x;
  if (in_SR_LANEID == in_threadIdx_x) {
    *(int *)(ulong)param_4 = in_threadIdx_x;
  }
  if (in_R233 <= in_threadIdx_x) {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    iVar1 = Hfma2(0,in_threadIdx_x,in_threadIdx_x);
    iVar3 = AtomicCAS(in_threadIdx_x * in_R95 + param_2,iVar1,in_threadIdx_x);
  }
  Redux(in_threadIdx_x);
  VoteAny(in_threadIdx_x);
  iVar3 = iVar3 * in_threadIdx_x + in_R95;
  AtomicExch((iVar3 + in_R10 + in_threadIdx_x) * in_threadIdx_x + param_2,iVar2);
  if (in_SR_LANEID == in_threadIdx_x) {
    *(int *)((long)(iVar3 + iVar1 + in_threadIdx_x) * (long)in_threadIdx_x + (ulong)param_2 &
            0xffffffff) = in_threadIdx_x;
  }
  return;
}

