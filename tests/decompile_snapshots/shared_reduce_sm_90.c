// program: shared_reduce_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === shared_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x0000020c) overlaps instruction at (global,0x00000200)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
void shared_reduce(int *param_1,undefined4 param_2,float *param_3,undefined4 param_4)
{
  int iVar1;
  float *pfVar2;
  float fVar3;
  float *pfVar4;
  int *piVar5;
  int iVar6;
  int in_blockIdx_x;
  pfVar2 = (float *)CONCAT44(param_4,param_3);
  piVar5 = (int *)(in_blockIdx_x * *param_1 + (int)param_1);
  if ((int)piVar5 < *param_1) {
    pfVar2 = (float *)((long)(int)piVar5 * (long)(int)_UNK_constmem_00000000 +
                      (ulong)_UNK_constmem_00000000);
    param_3 = (float *)pfVar2;
    param_1 = (int *)*pfVar2;
  }
  fVar3 = (float)((ulong)pfVar2 >> 0x20);
  iVar6 = ReadSpecialReg(param_1);
  pfVar4 = (float *)(iVar6 * 2 + (int)param_1);
                    /* SHARED MEMORY: per-block scratchpad */
  *pfVar4 = (float)param_1;
                    /* __syncthreads() — block-level barrier */
  BarrierSync(param_1);
  if (iVar6 < (int)param_1) {
    param_3 = (float *)((int)param_1 * _UNK_constmem_00000000 + (int)pfVar4);
                    /* SHARED MEMORY: per-block scratchpad */
    fVar3 = *pfVar4;
  }
  iVar1 = (int)((ZEXT48(param_1) << 0x20) >> (_UNK_constmem_00000000 & 0x1f));
                    /* SHARED MEMORY: per-block scratchpad */
  if (iVar6 < (int)param_1) {
                    /* SHARED MEMORY: per-block scratchpad */
    *pfVar4 = fVar3 + *param_3;
  }
                    /* __syncthreads() — block-level barrier */
  BarrierSync(iVar1);
  if (iVar1 == 0) {
    if (iVar6 == 0) {
      ReadSpecialReg(0);
                    /* SHARED MEMORY: per-block scratchpad */
      *(undefined4 *)
       ((long)in_blockIdx_x * (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000) =
           uShared00000000;
      return;
    }
    return;
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

