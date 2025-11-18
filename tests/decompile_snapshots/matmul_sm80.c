// program: matmul_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  uint uVar1;
  int *piVar2;
  int *piVar3;
  int iVar4;
  int *piVar5;
  float fVar6;
  uint uVar7;
  float *pfVar8;
  float *pfVar9;
  float fVar10;
  int in_R12;
  uint uVar11;
  int iVar12;
  int *piVar13;
  int in_R32;
  int in_R64;
  int in_R240;
  int in_R248;
  int in_R252;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  piVar3 = (int *)(in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x);
  iVar4 = in_blockIdx_y * DAT_constmem_00000004 + in_threadIdx_y;
  if ((int)param_6 <= iVar4) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  piVar13 = (int *)Hfma2(0,piVar3,piVar3);
  uVar1 = iVar4 * param_6;
  if ((int)param_6 < DAT_constmem_00000028) goto LAB_global_00000c00;
  uVar7 = param_6 & uVar1 & (uint)piVar3;
  piVar5 = piVar3;
  piVar13 = piVar3;
  if ((int)uVar1 <= (int)param_6) {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    iVar12 = Hfma2(0,piVar3,piVar3);
    iVar4 = *piVar3;
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    piVar5 = (int *)Hfma2(0,piVar3,piVar3);
    uVar11 = (int)piVar3 * iVar12 + param_2;
    if (0 < iVar4) {
      Plop3(piVar3,piVar3,piVar3);
      if (in_R12 < iVar4) {
        Plop3(piVar3,piVar3,piVar3);
        do {
          pfVar8 = (float *)((long)(int)uVar1 * (long)_UNK_constmem_00000000 + ZEXT48(piVar3));
          piVar2 = (int *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                          ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                           ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                             ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                              ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                               ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                                ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                                 ((long)(int)param_6 * (long)_UNK_constmem_00000000 + (ulong)uVar11
                                 & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) &
                             0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff));
          pfVar9 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                             ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                              ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                               ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                                ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                                 ((ulong)piVar2 & 0xffffffff) & 0xffffffff) & 0xffffffff) &
                              0xffffffff) & 0xffffffff) & 0xffffffff));
          iVar12 = iVar4 + in_R240;
          iVar4 = iVar12 + in_R64 + (int)piVar3;
          piVar5 = (int *)((int)piVar5 + *piVar2 + (int)piVar3);
          uVar11 = param_6 * _UNK_constmem_00000000 + (int)pfVar9;
          piVar13 = (int *)(*pfVar9 * *pfVar8 + (float)piVar3);
        } while ((int)pfVar8 < iVar12);
      }
      if ((int)piVar5 < iVar4) {
        pfVar8 = (float *)((long)(int)uVar1 * (long)_UNK_constmem_00000000 + ZEXT48(piVar3));
        pfVar9 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                          ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                           ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                            ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                             ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                              ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                               ((long)(int)param_6 * (long)_UNK_constmem_00000000 + (ulong)uVar11 &
                               0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) & 0xffffffff) &
                          0xffffffff));
        Plop3(piVar3,piVar3,piVar3);
        piVar5 = (int *)((int)piVar5 + (int)pfVar8 + (int)piVar3);
        iVar4 = (int)piVar3 + in_R248 + iVar4 + in_R32;
        uVar11 = param_6 * _UNK_constmem_00000000 + (int)pfVar9;
        piVar13 = (int *)(*pfVar9 * *pfVar8 + (float)piVar3);
      }
      if (iVar4 == 0) goto LAB_global_00000b00;
    }
    do {
      pfVar8 = (float *)((long)(int)uVar1 * (long)_UNK_constmem_00000000 + ZEXT48(piVar3));
      pfVar9 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                        ((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                         ((long)(int)param_6 * (long)_UNK_constmem_00000000 + (ulong)uVar11 &
                         0xffffffff) & 0xffffffff));
      iVar12 = iVar4 + in_R252;
      iVar4 = iVar12 + (int)*pfVar8 + (int)piVar3;
      piVar5 = (int *)((int)piVar5 * 2 + (int)piVar3);
      uVar11 = param_6 * _UNK_constmem_00000000 + (int)pfVar9;
      piVar13 = (int *)(*pfVar9 * *pfVar8 + (float)piVar3);
    } while (iVar12 != 0);
  }
LAB_global_00000b00:
  if (uVar7 != 0) {
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
    iVar4 = Hfma2(0,piVar5,piVar3);
    pfVar8 = (float *)((long)((int)(uVar1 + (int)piVar5) + (int)piVar3) * (long)iVar4 +
                      (ulong)param_0);
    pfVar9 = (float *)((long)(int)((int)piVar5 * param_6 + (int)piVar3) * (long)iVar4 +
                      (ulong)param_2);
    do {
      fVar10 = *pfVar9;
      fVar6 = *pfVar8;
      pfVar9 = (float *)((long)(int)param_6 * (long)_UNK_constmem_00000000 +
                        ((ulong)pfVar9 & 0xffffffff));
      pfVar8 = (float *)CONCAT44((int)((ulong)pfVar8 >> 0x20) + (int)piVar3,
                                 (int)pfVar8 + (int)fVar6 + (int)piVar3);
      piVar13 = (int *)(fVar10 * fVar6 + (float)piVar3);
    } while (uVar7 != 0);
  }
LAB_global_00000c00:
  *(int **)((long)(int)((int)piVar3 * 2 + uVar1) * (long)(int)piVar3 + (ulong)param_4) = piVar13;
  return;
}

