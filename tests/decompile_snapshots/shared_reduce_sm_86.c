// program: shared_reduce_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === shared_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
void shared_reduce(int *param_1)
{
  ulong uVar1;
  float *pfVar2;
  float *pfVar3;
  int *piVar4;
  float fVar5;
  int iVar6;
  uint in_R10;
  undefined4 in_R63;
  bool bVar7;
  float *in_threadIdx_x;
  iVar6 = *param_1;
  pfVar3 = (float *)(iVar6 * _UNK_constmem_00000000 + (int)in_threadIdx_x);
  if ((int)pfVar3 < param_4) {
    pfVar2 = (float *)((long)(int)pfVar3 * (long)(int)param_1 + (ulong)param_0);
    pfVar3 = (float *)pfVar2;
    param_1 = (int *)*pfVar2;
  }
  fVar5 = (float)(CONCAT44(param_1,in_R63) >> (in_R10 & 0x1f));
                    /* SHARED MEMORY: per-block scratchpad */
  *in_threadIdx_x = (float)param_1;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(param_1);
  if (fVar5 != 0.0) {
    uVar1 = CONCAT44(param_1,in_threadIdx_x) >> ((uint)pfVar3 & 0x1f);
    param_1 = (int *)uVar1;
    piVar4 = param_1;
    do {
      bVar7 = (int)in_threadIdx_x < (int)piVar4;
      if (bVar7) {
        pfVar3 = (float *)((int)piVar4 + (int)param_1);
                    /* SHARED MEMORY: per-block scratchpad */
        fVar5 = *in_threadIdx_x;
      }
      piVar4 = (int *)((uVar1 << 0x20) >> (in_R10 & 0x1f));
                    /* SHARED MEMORY: per-block scratchpad */
      if (bVar7) {
        fVar5 = fVar5 + *pfVar3;
                    /* SHARED MEMORY: per-block scratchpad */
        *in_threadIdx_x = fVar5;
      }
                    /* __syncthreads() — block-level barrier */
      BarrierSync(param_1);
    } while (piVar4 != (int *)0x0);
  }
  if (in_threadIdx_x != (float *)0x0) {
    return;
  }
                    /* SHARED MEMORY: per-block scratchpad */
  *(undefined4 *)((long)iVar6 * (long)(int)param_1 + (ulong)param_2) = uShared00000000;
  return;
}

