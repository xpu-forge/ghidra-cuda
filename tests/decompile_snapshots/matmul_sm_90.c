// program: matmul_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x00000128) overlaps instruction at (global,0x00000120)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x00000128) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  int iVar1;
  int *piVar2;
  uint uVar3;
  int iVar4;
  int iVar5;
  int in_R12;
  int in_R32;
  int in_R240;
  int in_R248;
  int in_R252;
  int in_threadIdx_x;
  int in_blockIdx_x;
  int in_blockIdx_y;
  uVar3 = in_blockIdx_x * in_blockIdx_y + (int)_UNK_constmem_00000000;
  iVar5 = in_blockIdx_y * in_threadIdx_x + (int)_UNK_constmem_00000000;
  if ((int)_UNK_constmem_00000000 <= iVar5) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  Hfma2(0,_UNK_constmem_00000000,_UNK_constmem_00000000);
  iVar5 = iVar5 * (int)_UNK_constmem_00000000 + (int)_UNK_constmem_00000000;
                    /* WARNING: Bad instruction - Truncating control flow here */
  if ((int)_UNK_constmem_00000000 < (int)uVar3) {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  if ((int)_UNK_constmem_00000000 < 1) {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  Plop3(_UNK_constmem_00000000,_UNK_constmem_00000000,_UNK_constmem_00000000);
  if ((int)_UNK_constmem_00000000 <= in_R12) {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  Plop3(_UNK_constmem_00000000,_UNK_constmem_00000000,_UNK_constmem_00000000);
  piVar2 = (int *)((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                  ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                   ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                    ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                     ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                      ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                       ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                        ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                         (ulong)(uVar3 * (int)_UNK_constmem_00000000 + (int)_UNK_constmem_00000000)
                        & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) &
                   0xffffffff) & 0xffffffff));
  if (iVar5 * (int)_UNK_constmem_00000000 + (int)_UNK_constmem_00000000 <
      (int)_UNK_constmem_00000000 + in_R240) {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  Plop3(_UNK_constmem_00000000,_UNK_constmem_00000000,_UNK_constmem_00000000);
  iVar1 = (int)_UNK_constmem_00000000 + in_R240 + *piVar2 + (int)_UNK_constmem_00000000 * 3 +
          in_R248 + *(int *)((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                            ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000 +
                             ((long)(int)_UNK_constmem_00000000 * (long)(int)_UNK_constmem_00000000
                              + ((long)(int)_UNK_constmem_00000000 *
                                 (long)(int)_UNK_constmem_00000000 +
                                 ((long)(int)_UNK_constmem_00000000 *
                                  (long)(int)_UNK_constmem_00000000 +
                                  ((long)(int)_UNK_constmem_00000000 *
                                   (long)(int)_UNK_constmem_00000000 +
                                   ((long)(int)_UNK_constmem_00000000 *
                                    (long)(int)_UNK_constmem_00000000 +
                                    ((long)(int)_UNK_constmem_00000000 *
                                     (long)(int)_UNK_constmem_00000000 +
                                     ((long)(int)_UNK_constmem_00000000 *
                                      (long)(int)_UNK_constmem_00000000 +
                                      ((long)(int)_UNK_constmem_00000000 *
                                       (long)(int)_UNK_constmem_00000000 +
                                       ((long)(int)_UNK_constmem_00000000 *
                                        (long)(int)_UNK_constmem_00000000 +
                                        ((long)(int)_UNK_constmem_00000000 *
                                         (long)(int)_UNK_constmem_00000000 +
                                         ((ulong)piVar2 & 0xffffffff) & 0xffffffff) & 0xffffffff) &
                                      0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) &
                                  0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff
                            )) + in_R32 + in_R252;
  iVar4 = iVar1 * 2 + (int)_UNK_constmem_00000000;
  if (iVar1 == 0) {
    if (((uint)_UNK_constmem_00000000 & uVar3 & (uint)_UNK_constmem_00000000) == 0) {
      *(float *)((long)(int)(uVar3 + iVar5 + (int)_UNK_constmem_00000000) *
                 (long)(int)_UNK_constmem_00000000 + (ulong)(uint)_UNK_constmem_00000000) =
           *(float *)((long)((int)_UNK_constmem_00000000 * iVar4 + (int)_UNK_constmem_00000000) *
                      (long)(int)_UNK_constmem_00000000 + (ulong)(uint)_UNK_constmem_00000000) *
           *(float *)CONCAT44((int)((long)(iVar5 + iVar4 + (int)_UNK_constmem_00000000) *
                                    (long)(int)_UNK_constmem_00000000 +
                                    (ulong)(uint)_UNK_constmem_00000000 >> 0x20),
                              _UNK_constmem_00000000) + _UNK_constmem_00000000;
      return;
    }
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

