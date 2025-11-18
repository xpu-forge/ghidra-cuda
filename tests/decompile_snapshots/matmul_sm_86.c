// program: matmul_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  int iVar1;
  float *pfVar2;
  int *piVar3;
  int *piVar4;
  float *pfVar5;
  float *pfVar6;
  float *pfVar7;
  long lVar8;
  float fVar9;
  float *pfVar10;
  uint uVar11;
  int in_R12;
  float *pfVar12;
  uint uVar13;
  int iVar14;
  int iVar15;
  float in_R32;
  float *pfVar16;
  int in_R240;
  int in_R248;
  int in_R252;
  uint in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  pfVar7 = (float *)(in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x);
  iVar14 = in_blockIdx_y * DAT_constmem_00000004 + in_threadIdx_y;
  if ((int)param_6 <= iVar14) {
    return;
  }
  fVar9 = *pfVar7;
  iVar14 = iVar14 * param_6;
  pfVar16 = pfVar7;
  if ((int)param_6 < DAT_constmem_00000028) goto LAB_global_00000c20;
  uVar13 = param_6 & in_threadIdx_x & (uint)pfVar7;
  pfVar12 = pfVar7;
  if ((int)in_threadIdx_x <= (int)param_6) {
    iVar15 = uVar13 + param_6;
    uVar11 = (int)pfVar7 * (int)pfVar7 + param_2;
    if (0 < iVar15) {
      Plop3(pfVar7,pfVar7,pfVar7);
      if (in_R12 < iVar15) {
        Plop3(pfVar7,pfVar7,pfVar7);
        do {
          pfVar10 = (float *)((long)iVar14 * (long)_UNK_constmem_00000000 + ZEXT48(pfVar7));
          pfVar2 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                             ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                              ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                               ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                                ((long)(int)param_6 * (long)_UNK_constmem_00000000 + (ulong)uVar11 &
                                0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff))
          ;
          piVar3 = (int *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                          ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                           ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                             ((ulong)pfVar2 & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff))
          ;
          piVar4 = (int *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                          ((ulong)piVar3 & 0xffffffff));
          pfVar5 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                             ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                              ((ulong)piVar4 & 0xffffffff) & 0xffffffff) & 0xffffffff));
          pfVar6 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((ulong)pfVar5 & 0xffffffff));
          in_R32 = *pfVar2 * *pfVar10 + (float)pfVar7;
          iVar15 = iVar15 + in_R240;
          pfVar12 = (float *)((int)pfVar12 + *piVar4 + (int)pfVar7);
          fVar9 = *pfVar5 * *pfVar10 + (float)pfVar7;
          uVar11 = param_6 * _UNK_constmem_00000000 + (int)pfVar6;
          pfVar16 = (float *)(*pfVar6 * *pfVar10 + (float)pfVar7);
        } while (*piVar3 < iVar15);
      }
      if ((int)fVar9 < iVar15) {
        iVar1 = param_6 * _UNK_constmem_00000000 +
                param_6 * _UNK_constmem_00000000 +
                param_6 * _UNK_constmem_00000000 +
                param_6 * _UNK_constmem_00000000 + param_6 * _UNK_constmem_00000000 + uVar11;
        pfVar10 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                           (ulong)(param_6 * _UNK_constmem_00000000 + iVar1));
        Plop3(pfVar7,pfVar7,pfVar7);
        pfVar12 = (float *)((int)pfVar12 + iVar1 + (int)pfVar7);
        iVar15 = iVar15 + in_R248;
        uVar11 = (int)pfVar7 + param_6 * _UNK_constmem_00000000 + (int)pfVar10 + (int)in_R32;
        pfVar16 = (float *)(*pfVar10 *
                            *(float *)((long)iVar14 * (long)_UNK_constmem_00000000 + ZEXT48(pfVar7))
                           + (float)pfVar7);
      }
      if (iVar15 == 0) goto LAB_global_00000b00;
    }
    do {
      pfVar10 = (float *)((long)iVar14 * (long)_UNK_constmem_00000000 + ZEXT48(pfVar7));
      pfVar2 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                        ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                         ((long)(int)param_6 * (long)_UNK_constmem_00000000 + (ulong)uVar11 &
                         0xffffffff) & 0xffffffff));
      iVar15 = iVar15 + in_R252;
      pfVar12 = (float *)((int)pfVar12 + (int)pfVar10 + (int)pfVar7);
      uVar11 = param_6 * _UNK_constmem_00000000 + (int)pfVar2;
      pfVar16 = (float *)(*pfVar2 * *pfVar10 + (float)pfVar7);
    } while (iVar15 != 0);
  }
LAB_global_00000b00:
  if (uVar13 != 0) {
    lVar8 = (long)((int)(iVar14 + (int)pfVar12) + (int)pfVar7) * (long)(int)pfVar7 + (ulong)param_0;
    pfVar10 = (float *)((long)(int)((int)pfVar12 * param_6 + (int)pfVar7) * (long)(int)pfVar7 +
                       (ulong)param_2);
    do {
      iVar15 = (int)((ulong)lVar8 >> 0x20);
      fVar9 = *pfVar10;
      pfVar10 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                         ((ulong)pfVar10 & 0xffffffff));
      lVar8 = (ulong)(uint)(iVar15 + (int)pfVar7) << 0x20;
      pfVar16 = (float *)(fVar9 * *(float *)CONCAT44(iVar15,pfVar7) + (float)pfVar7);
    } while (uVar13 != 0);
  }
LAB_global_00000c20:
  *(float **)((long)((int)pfVar7 * 2 + iVar14) * (long)(int)pfVar7 + (ulong)param_4) = pfVar16;
  return;
}

