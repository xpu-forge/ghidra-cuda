// program: branch_heavy_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === branch_heavy ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x0000052c) overlaps instruction at (global,0x00000520)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* branch_heavy(int const*, int*, int) */
void branch_heavy(int *param_1)
{
  int iVar1;
  int *piVar2;
  int *piVar3;
  int iVar4;
  int *piVar5;
  int in_R9;
  int in_R232;
  int *in_threadIdx_x;
  int in_blockIdx_x;
  piVar3 = (int *)(in_blockIdx_x * *param_1 + (int)in_threadIdx_x);
  if (*in_threadIdx_x <= (int)piVar3) {
    return;
  }
  iVar4 = *(int *)((long)(int)piVar3 * (long)(int)_UNK_constmem_00000000 +
                  (ulong)_UNK_constmem_00000000);
                    /* >> DIVERGENT REGION START — warp threads may take different paths */
  iVar1 = 0;
  if (in_R232 < iVar4) {
    iVar1 = iVar4 * _UNK_constmem_00000000 +
            (int)((ulong)((long)iVar4 * (long)DAT_constmem_00000124) >> 0x20) * 2;
  }
  else {
    in_R9 = 0;
  }
  iVar4 = iVar1 + -1;
  if (_UNK_constmem_00000000 != 0) {
    iVar4 = iVar1 + 1;
  }
  piVar2 = (int *)(iVar4 * _UNK_constmem_00000000 + iVar4);
  if (in_R9 <= iVar4) {
    piVar5 = (int *)0x0;
    if ((int)piVar2 < 1) {
      piVar5 = piVar2;
    }
    *(int **)CONCAT44(piVar3,(int)piVar3 + *piVar2) = piVar5;
    return;
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

