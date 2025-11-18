// program: shared_reduce_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === shared_reduce ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x0000020c) overlaps instruction at (global,0x00000200)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* shared_reduce(float*, float*, int) */
uint shared_reduce(uint param_1,undefined4 param_2,undefined4 param_3,uint param_4)
{
  long lVar1;
  float fVar2;
  int iVar3;
  float *pfVar4;
  int in_blockIdx_x;
  lVar1 = (ulong)param_4 << 0x20;
  iVar3 = in_blockIdx_x * _UNK_constmem_00000000 + param_1;
  if (iVar3 < (int)_UNK_constmem_00000000) {
    lVar1 = (long)iVar3 * (long)(int)_UNK_constmem_00000000 + (ulong)_UNK_constmem_00000000;
  }
  fVar2 = (float)((ulong)lVar1 >> 0x20);
  iVar3 = ReadSpecialReg(param_1);
  pfVar4 = (float *)(_UNK_constmem_00000000 + iVar3 + param_1);
                    /* SHARED MEMORY: per-block scratchpad */
  *pfVar4 = (float)(iVar3 + param_1);
                    /* __syncthreads() — block-level barrier */
  BarrierSync(param_1);
  iVar3 = (int)(((ulong)param_1 << 0x20) >> (_UNK_constmem_00000000 & 0x1f));
  if ((int)_UNK_constmem_00000000 < iVar3) {
                    /* SHARED MEMORY: per-block scratchpad */
    fVar2 = *pfVar4;
                    /* SHARED MEMORY: per-block scratchpad */
                    /* SHARED MEMORY: per-block scratchpad */
    *pfVar4 = *(float *)(iVar3 + (int)pfVar4) + fVar2;
  }
                    /* __syncthreads() — block-level barrier */
  BarrierSync(param_1);
  if ((int)param_1 <= (int)fVar2) {
    if (_UNK_constmem_00000000 == 0) {
      ReadSpecialReg(param_1);
                    /* SHARED MEMORY: per-block scratchpad */
      _shared_reduce = uShared00000000;
      return param_1;
    }
    return param_1;
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

