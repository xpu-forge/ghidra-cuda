// program: tiled_matmul_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === tiled_matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(float param_1)
{
  float fVar1;
  int iVar2;
  int iVar3;
  float *pfVar4;
  undefined4 in_R8;
  float *pfVar5;
  undefined4 in_R9;
  float fVar6;
  float in_R15;
  int iVar7;
  int iVar8;
  int iVar9;
  float *pfVar10;
  float fVar11;
  uint in_R31;
  int in_R96;
  bool bVar12;
  bool bVar13;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  pfVar5 = (float *)CONCAT44(in_R9,in_R8);
  fVar1 = (float)(in_blockIdx_x + in_threadIdx_x);
  iVar2 = in_blockIdx_y + in_threadIdx_y;
  if (DAT_constmem_00000028 <= in_R96) {
    iVar7 = iVar2 * param_8 + in_threadIdx_x;
    iVar8 = in_blockIdx_x + in_threadIdx_y * param_7 + in_threadIdx_x;
    pfVar10 = (float *)(in_threadIdx_x * _UNK_constmem_00000000 +
                       in_threadIdx_y * _UNK_constmem_00000000);
    pfVar4 = (float *)CONCAT44((int)(((ulong)(uint)fVar1 << 0x20) >> (in_R31 & 0x1f)) +
                               in_R96 + (int)in_R15 + (int)fVar1,fVar1);
    iVar9 = in_threadIdx_x + (int)fVar1;
    do {
      bVar13 = iVar2 < param_6;
      bVar12 = (int)fVar1 < param_7;
      if (bVar13) {
        pfVar4 = (float *)CONCAT44((int)((ulong)pfVar4 >> 0x20),fVar1);
      }
      if (bVar12) {
        pfVar5 = (float *)CONCAT44(fVar1,(int)pfVar5);
      }
      if (bVar13) {
        pfVar4 = (float *)((long)iVar7 * (long)(int)pfVar4 + (ulong)param_0);
      }
      if (bVar12) {
        pfVar5 = (float *)((long)iVar8 * (long)(int)((ulong)pfVar5 >> 0x20) + (ulong)param_2);
      }
      iVar3 = (int)pfVar4;
      fVar6 = fVar1;
      if (bVar13) {
        fVar6 = *pfVar4;
      }
      fVar11 = fVar1;
      if (bVar12) {
        fVar11 = *pfVar5;
      }
      in_threadIdx_x = in_threadIdx_x * 2 + (int)fVar1;
      iVar7 = iVar7 + in_threadIdx_x + (int)fVar1;
                    /* SHARED MEMORY: per-block scratchpad */
      *pfVar10 = fVar6;
                    /* SHARED MEMORY: per-block scratchpad */
      pfVar10[1] = fVar11;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(fVar1);
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      pfVar5 = (float *)CONCAT44((int)((ulong)pfVar5 >> 0x20),
                                 *(undefined4 *)(in_threadIdx_y * _UNK_constmem_00000000));
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      iVar8 = (int)fVar1 * param_7 + iVar8;
                    /* SHARED MEMORY: per-block scratchpad */
      fVar6 = *(float *)(iVar9 + 3);
      pfVar4 = (float *)CONCAT44(fVar1,fVar6);
      param_1 = fVar6 * in_R15 + fVar1;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(fVar1);
    } while (iVar3 + DAT_constmem_00000028 + (int)fVar1 <
             (int)(((ulong)(uint)fVar1 << 0x20) >> ((uint)fVar1 & 0x1f)));
  }
  if (param_6 <= iVar2) {
    return;
  }
  *(float *)((long)(iVar2 * param_7 + (int)fVar1) * (long)(int)fVar1 + (ulong)param_4) = param_1;
  return;
}

