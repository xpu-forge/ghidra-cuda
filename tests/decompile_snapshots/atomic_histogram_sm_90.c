// program: atomic_histogram_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === atomic_histogram ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000010 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* atomic_histogram(int const*, int*, int*, int, int) */
void atomic_histogram(int *param_1)
{
  ulong uVar1;
  float fVar2;
  float fVar3;
  int *piVar4;
  undefined4 uVar5;
  int iVar6;
  float in_SR_LANEID;
  int *in_threadIdx_x;
  int in_blockIdx_x;
  piVar4 = (int *)(in_blockIdx_x * *param_1 + (int)in_threadIdx_x);
  if ((int)piVar4 < *in_threadIdx_x) {
    fVar2 = *(float *)((long)(int)piVar4 * (long)(int)_UNK_constmem_00000000 +
                      (ulong)(uint)_UNK_constmem_00000000);
    VoteAny(fVar2);
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    uVar5 = Hfma2(0,_UNK_constmem_00000000,fVar2);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
    Redux(fVar2);
    fVar3 = (float)((int)fVar2 *
                    ((int)((ulong)(uint)((int)((ulong)(uint)(int)fVar2 *
                                               (ulong)(uint)(((int)fVar2 + (int)fVar2) * (int)fVar2
                                                            + (int)fVar2) >> 0x20) + (int)fVar2) *
                           (ulong)(uint)fVar2 >> 0x20) + (int)fVar2 * 2) + (int)fVar2);
    if ((int)fVar2 <= (int)fVar3) {
      fVar3 = (float)((int)fVar3 * (int)_UNK_constmem_00000000 + (int)fVar2);
    }
    if ((int)fVar2 <= (int)fVar3) {
      fVar3 = (float)((int)fVar3 + (int)fVar2 * 2);
    }
    if ((int)fVar2 < 0) {
      fVar3 = fVar2;
    }
    if (_UNK_constmem_00000000 == 0.0) {
      fVar3 = 0.0;
    }
    *(undefined4 *)
     ((long)(int)fVar3 * (long)(int)_UNK_constmem_00000000 + (ulong)(uint)_UNK_constmem_00000000 &
     0xffffffff) = uVar5;
    if (in_SR_LANEID == _UNK_constmem_00000000) {
      *(float *)(ulong)(uint)_UNK_constmem_00000000 = fVar2;
    }
    AtomicCAS((int)_UNK_constmem_00000000 * (int)_UNK_constmem_00000000 +
              (int)_UNK_constmem_00000000,fVar2,fVar2);
    DepBarrier();
                    /* << RECONVERGENCE POINT — all warp threads rejoin */
    Redux(fVar2);
    VoteAny(fVar2);
    uVar1 = (long)((int)_UNK_constmem_00000000 + (int)fVar2 * 2) * (long)(int)_UNK_constmem_00000000
            + (ulong)(uint)fVar2;
    iVar6 = AtomicExch(((int)_UNK_constmem_00000000 + 1U) * (int)_UNK_constmem_00000000 + (int)fVar2
                       ,piVar4);
    if (in_SR_LANEID == fVar2) {
      *(int *)(uVar1 & 0xffffffff) = iVar6 * (int)(uVar1 >> 0x20) + (int)fVar2;
    }
    return;
  }
  return;
}

