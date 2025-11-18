// program: tiled_matmul_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === tiled_matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x000000c4) overlaps instruction at (global,0x000000c0)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Removing unreachable block (global,0x000000b0) */
/* WARNING: Removing unreachable block (global,0x000000c4) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(undefined4 param_1)
{
  undefined4 *puVar1;
  uint *puVar2;
  int iVar3;
  uint uVar4;
  uint uVar5;
  uint uVar6;
  int iVar7;
  uint uVar8;
  int iVar9;
  int in_R11;
  uint *puVar10;
  undefined4 uVar11;
  bool bVar12;
  int in_threadIdx_x;
  uint *in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  Hfma2(0,param_1,param_1);
  iVar3 = in_blockIdx_y + (int)in_threadIdx_y;
  iVar9 = ReadSpecialReg(in_threadIdx_y);
                    /* WARNING: Bad instruction - Truncating control flow here */
  uVar4 = _UNK_constmem_00000000 + 0xf;
  iVar7 = (int)in_threadIdx_y + iVar9 + uVar4 * 2;
  uVar5 = (int)in_threadIdx_y + iVar7;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  uVar11 = Hfma2(0,in_threadIdx_y,in_threadIdx_y);
  bVar12 = in_blockIdx_x + in_threadIdx_x < (int)_UNK_constmem_00000000;
  uVar8 = *in_threadIdx_y;
  if (iVar3 < (int)*in_threadIdx_y) {
    uVar8 = _UNK_constmem_00000000;
  }
  puVar1 = (undefined4 *)CONCAT44(iVar9,uVar8);
  uVar6 = uVar5;
  if (bVar12) {
    uVar6 = _UNK_constmem_00000000;
  }
  puVar10 = in_threadIdx_y;
  if (iVar3 < (int)*in_threadIdx_y) {
    puVar1 = (undefined4 *)
             ((long)(int)(iVar3 * _UNK_constmem_00000000 + (int)in_threadIdx_y) *
              (long)(int)_UNK_constmem_00000000 + (ulong)uVar8);
    puVar10 = (uint *)*puVar1;
  }
  if (bVar12) {
    uVar11 = *(undefined4 *)
              ((long)(int)((int)in_threadIdx_y * 2 +
                          (int)in_threadIdx_y * *in_threadIdx_y + uVar4 * 2) *
               (long)(int)_UNK_constmem_00000000 + (ulong)uVar6);
  }
  puVar2 = in_threadIdx_y + 4;
                    /* SHARED MEMORY: per-block scratchpad */
  *(uint **)((int)in_threadIdx_y + in_threadIdx_x * _UNK_constmem_00000000 + iVar9 + uVar4) =
       puVar10;
                    /* SHARED MEMORY: per-block scratchpad */
  *(undefined4 *)(in_threadIdx_x + uVar5) = uVar11;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(puVar2);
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
                    /* SHARED MEMORY: per-block scratchpad */
                    /* __syncthreads() — block-level barrier */
  BarrierSync(puVar2);
  if ((int)(uVar6 + _UNK_constmem_00000000 + (int)in_threadIdx_y) <
      (int)((ZEXT48(in_threadIdx_y) << 0x20) >> (uVar4 & 0x1f))) {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  if ((int)*puVar2 <= iVar3) {
    return;
  }
  *(float *)((long)(int)(iVar3 * in_R11 + (int)puVar2) * (long)(int)_UNK_constmem_00000000 +
            (ulong)_UNK_constmem_00000000) =
       *(float *)(in_threadIdx_x + iVar7 + 3) * (float)((ulong)puVar1 >> 0x20) + (float)puVar2;
  return;
}

