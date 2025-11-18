// program: matmul_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x00000144) overlaps instruction at (global,0x00000140)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  long lVar1;
  ulong uVar2;
  int *piVar3;
  long lVar4;
  float fVar5;
  int *piVar6;
  float *pfVar7;
  int iVar8;
  int iVar9;
  float fVar10;
  float *pfVar11;
  int iVar12;
  int iVar14;
  uint *puVar13;
  int iVar15;
  float fVar16;
  int iVar17;
  uint *puVar18;
  uint in_R16;
  float fVar19;
  float fVar20;
  float fVar21;
  char cVar22;
  char cVar23;
  int in_threadIdx_y;
  iVar8 = ReadSpecialReg(in_threadIdx_y);
  iVar9 = ReadSpecialReg(in_threadIdx_y);
  iVar8 = (int)_UNK_constmem_00000000 * iVar8 + in_threadIdx_y;
  fVar5 = (float)((int)_UNK_constmem_00000000 * iVar9 + in_threadIdx_y);
  if ((int)_UNK_constmem_00000000 <= iVar8) {
    return;
  }
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  Hfma2(0,fVar5,fVar5);
  cVar22 = Plop3(fVar5,fVar5,fVar5);
  if (cVar22 == '\0') {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  lVar1 = (long)(iVar8 * (int)_UNK_constmem_00000000 + (int)fVar5) *
          (long)(int)_UNK_constmem_00000000 + (ulong)(uint)fVar5;
  lVar4 = (ulong)(uint)_UNK_constmem_00000000 * (ulong)in_R16 + (ulong)(uint)fVar5;
  iVar17 = (int)((ulong)lVar4 >> 0x20);
  iVar8 = (int)_UNK_constmem_00000000 * (int)lVar4 + (int)fVar5;
  piVar6 = (int *)CONCAT44((int)((ulong)lVar1 >> 0x20) + (int)fVar5,(int)lVar1 + in_R16 + (int)fVar5
                          );
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  iVar15 = Hfma2(0,fVar5,fVar5);
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  iVar9 = Hfma2(0,fVar5,fVar5);
  piVar3 = (int *)((long)iVar8 * (long)iVar9 + (ulong)(uint)_UNK_constmem_00000000);
                    /* FP16x2: packed half-precision FMA (2 ops in parallel) */
  Hfma2(0,(int)piVar3,fVar5);
  iVar12 = *(int *)((long)iVar8 * (long)(int)fVar5 + (ulong)(uint)_UNK_constmem_00000000);
  iVar9 = *piVar3 + iVar12 + (int)fVar5;
  fVar21 = *(float *)((long)piVar6 + -1) *
           *(float *)((long)iVar8 * (long)iVar15 + (ulong)(uint)_UNK_constmem_00000000) + fVar5;
  if (*piVar6 + iVar12 + (int)fVar5 != 0) {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  if (((uint)fVar21 & (uint)fVar5 & (uint)fVar5) != 0) {
    Plop3(fVar5,fVar5,fVar5);
    iVar12 = iVar17 + iVar9 + (int)fVar5;
    iVar15 = iVar12 + (int)_UNK_constmem_00000000;
    iVar12 = iVar12 + (int)fVar5 * (int)fVar21 + (int)fVar5;
    pfVar7 = (float *)CONCAT44(iVar12,iVar15);
    iVar9 = (iVar17 + iVar9) * 2 + (int)fVar5 * 3;
    iVar8 = (int)fVar5 * 2 + iVar9;
    uVar2 = (long)iVar9 * (long)(int)_UNK_constmem_00000000 + (ulong)(uint)_UNK_constmem_00000000;
    fVar20 = (float)uVar2;
    iVar9 = (int)(uVar2 >> 0x20);
    iVar14 = (int)fVar5 + iVar9;
    fVar19 = *pfVar7;
    puVar18 = (uint *)CONCAT44(fVar5,*(undefined4 *)
                                      ((long)(int)fVar5 * (long)(int)_UNK_constmem_00000000 +
                                      (uVar2 & 0xffffffff)));
    cVar23 = Plop3(fVar5,fVar5,fVar5);
    cVar22 = Plop3(fVar5,fVar5,fVar5);
    fVar10 = fVar20;
    if (cVar22 != '\0') {
      fVar10 = _UNK_constmem_00000000;
    }
    fVar16 = _UNK_constmem_00000000;
    if (cVar23 != '\0') {
      fVar10 = (float)(iVar17 + *(int *)CONCAT44(iVar8 + iVar9,iVar8 + (int)fVar20) * 2 +
                                (int)fVar5 * 2);
      iVar12 = (int)fVar5 * (int)fVar21 + (int)fVar5;
      pfVar7 = (float *)CONCAT44(iVar12,iVar15);
      fVar16 = fVar19 * *(float *)CONCAT44(iVar14,(int)fVar5 + (int)fVar20) + fVar5;
    }
    if (cVar22 == '\0') {
      fVar19 = (float)(iVar17 + (int)fVar5);
    }
    if (cVar23 != '\0') {
      pfVar7 = (float *)CONCAT44((int)fVar10 + (int)fVar5,(int)fVar10 * 2);
      puVar18 = (uint *)((long)(int)fVar5 * (long)(int)_UNK_constmem_00000000 +
                        (ulong)(uint)(iVar12 * (int)_UNK_constmem_00000000 + (int)fVar5));
    }
    pfVar11 = (float *)CONCAT44(fVar5,fVar10);
    puVar13 = (uint *)CONCAT44(iVar14,fVar5);
    fVar20 = fVar5;
    if (cVar22 == '\0') {
      fVar20 = (float)((int)fVar5 * (int)fVar21 + (int)fVar5);
      pfVar11 = (float *)((long)(int)fVar19 * (long)(int)_UNK_constmem_00000000 +
                         (ulong)(uint)fVar10);
    }
    if (cVar23 != '\0') {
      puVar18 = (uint *)(ulong)*puVar18;
    }
    if (cVar22 == '\0') {
      puVar13 = (uint *)((long)(int)fVar20 * (long)(int)_UNK_constmem_00000000 + (ulong)(uint)fVar5)
      ;
    }
    fVar21 = (float)((ulong)pfVar11 >> 0x20);
    if (cVar23 != '\0') {
      pfVar7 = (float *)(ulong)(uint)*pfVar7;
    }
    if (cVar22 == '\0') {
      fVar21 = *pfVar11;
      puVar13 = (uint *)(ulong)*puVar13;
    }
    if (cVar23 != '\0') {
      fVar16 = SUB84(pfVar7,0) * SUB84(puVar18,0) + fVar5;
    }
    if (cVar22 == '\0') {
      fVar16 = fVar21 * SUB84(puVar13,0) + fVar5;
    }
    *(float *)((long)((int)fVar5 * 2 + iVar17) * (long)(int)_UNK_constmem_00000000 +
              (ulong)(uint)_UNK_constmem_00000000) = fVar16;
    return;
  }
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

