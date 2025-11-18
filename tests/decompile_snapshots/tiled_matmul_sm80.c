// program: tiled_matmul_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === tiled_matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(undefined4 *param_1)
{
  int iVar1;
  float fVar2;
  int iVar3;
  float fVar4;
  float *pfVar5;
  float in_R11;
  int iVar6;
  int iVar7;
  undefined4 *puVar8;
  float *pfVar9;
  float fVar10;
  undefined4 in_R24;
  float *pfVar11;
  undefined4 in_R25;
  float in_R96;
  bool bVar12;
  bool bVar13;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  pfVar11 = (float *)CONCAT44(in_R25,in_R24);
  pfVar5 = (float *)CONCAT44(in_blockIdx_x,*param_1);
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  fVar4 = (float)Hfma2(0,param_1,param_1);
  fVar2 = (float)(in_blockIdx_x + in_threadIdx_x);
  iVar3 = in_blockIdx_y + in_threadIdx_y;
  if (DAT_constmem_00000028 <= (int)in_R96) {
    puVar8 = (undefined4 *)(in_threadIdx_x + (int)fVar2);
    iVar6 = iVar3 * param_8 + in_threadIdx_x;
    iVar7 = in_blockIdx_x + in_threadIdx_y * param_7 + in_threadIdx_x;
    pfVar9 = (float *)(in_threadIdx_x * _UNK_constmem_00000000 +
                      in_threadIdx_y * _UNK_constmem_00000000);
    in_R96 = fVar2;
    do {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
      fVar4 = (float)Hfma2(0,fVar2,fVar2);
      bVar13 = iVar3 < param_6;
      bVar12 = (int)fVar2 < param_7;
      if (bVar13) {
        pfVar5 = (float *)CONCAT44((int)((ulong)pfVar5 >> 0x20),fVar2);
      }
      if (bVar12) {
        pfVar11 = (float *)CONCAT44(fVar2,(int)pfVar11);
      }
      if (bVar13) {
        pfVar5 = (float *)((long)iVar6 * (long)(int)pfVar5 + (ulong)param_0);
      }
      if (bVar12) {
        pfVar11 = (float *)((long)iVar7 * (long)(int)((ulong)pfVar11 >> 0x20) + (ulong)param_2);
      }
      fVar10 = fVar2;
      if (bVar13) {
        fVar10 = *pfVar5;
      }
      if (bVar12) {
        fVar4 = *pfVar11;
      }
      iVar1 = (int)in_R96 + DAT_constmem_00000028;
      in_threadIdx_x = in_threadIdx_x * 2 + (int)fVar2;
      iVar6 = iVar6 + in_threadIdx_x + (int)fVar2;
                    /* SHARED MEMORY: per-block scratchpad */
      *pfVar9 = fVar10;
                    /* SHARED MEMORY: per-block scratchpad */
      pfVar9[1] = fVar4;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(fVar2);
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
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
      pfVar11 = (float *)CONCAT44(*(float *)((int)puVar8 + 2) *
                                  *(float *)(in_threadIdx_y * _UNK_constmem_00000000) + fVar2,
                                  *(undefined4 *)((int)puVar8 + 3));
                    /* SHARED MEMORY: per-block scratchpad */
      in_R96 = *(float *)((int)puVar8 + 3);
      pfVar5 = (float *)CONCAT44(fVar2,*puVar8);
      iVar7 = (int)fVar2 * param_7 + iVar7;
      fVar4 = in_R96 * in_R11 + fVar2;
                    /* __syncthreads() — block-level barrier */
      BarrierSync(fVar2);
    } while (iVar1 + (int)fVar2 < (int)(((ulong)(uint)fVar2 << 0x20) >> ((uint)fVar2 & 0x1f)));
  }
  if (param_6 <= iVar3) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  iVar6 = Hfma2(0,in_R96,fVar2);
  *(float *)((long)(iVar3 * param_7 + (int)fVar2) * (long)iVar6 + (ulong)param_4) = fVar4;
  return;
}

