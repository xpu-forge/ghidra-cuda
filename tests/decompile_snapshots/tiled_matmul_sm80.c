// program: tiled_matmul_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === tiled_matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000060 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(undefined4 *param_1)
{
  float fVar1;
  int iVar2;
  float *pfVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  float *pfVar7;
  float fVar8;
  undefined4 in_R24;
  float *pfVar9;
  undefined4 in_R25;
  float fVar10;
  undefined4 in_R96;
  bool bVar11;
  char in_P1;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  pfVar9 = (float *)CONCAT44(in_R25,in_R24);
  Nop();
  pfVar3 = (float *)CONCAT44(in_blockIdx_x,*param_1);
  Hfma2(0,param_1,param_1);
  Nop();
  fVar1 = (float)(in_blockIdx_x + in_threadIdx_x);
  iVar2 = in_blockIdx_y + in_threadIdx_y;
  if (in_P1 != '\0') {
    Nop();
    iVar6 = in_threadIdx_x + (int)fVar1;
    iVar5 = in_blockIdx_x + in_threadIdx_y * _UNK_constmem_0000017c + in_threadIdx_x;
    pfVar7 = (float *)(in_threadIdx_x * _UNK_constmem_00000000 +
                      in_threadIdx_y * _UNK_constmem_00000000);
    Nop();
    do {
      fVar10 = (float)Hfma2(0,fVar1,fVar1);
      bVar11 = (int)fVar1 < _UNK_constmem_0000017c;
      Nop();
      Nop();
      if (iVar2 < _UNK_constmem_00000178) {
        pfVar3 = (float *)((long)(iVar2 * _UNK_constmem_00000180 + in_threadIdx_x) *
                           (long)(int)pfVar3 + (ulong)_UNK_constmem_00000160);
      }
      if (bVar11) {
        pfVar9 = (float *)((long)iVar5 * (long)(int)((ulong)pfVar9 >> 0x20) +
                          (ulong)_UNK_constmem_00000168);
      }
      iVar4 = (int)((ulong)pfVar3 >> 0x20);
      fVar8 = fVar1;
      if (iVar2 < _UNK_constmem_00000178) {
        fVar8 = *pfVar3;
      }
      if (bVar11) {
        fVar10 = *pfVar9;
      }
      Nop();
      Nop();
      Nop();
      Nop();
      *pfVar7 = fVar8;
      pfVar7[0x100] = fVar10;
      BarrierSync(fVar1);
      pfVar3 = (float *)CONCAT44(iVar4,*(undefined4 *)(iVar6 + 0x80));
      pfVar9 = (float *)CONCAT44(*(float *)(iVar6 + 0x200) *
                                 *(float *)(in_threadIdx_y * _UNK_constmem_00000000 + 0x20) + fVar1,
                                 *(undefined4 *)(iVar6 + 0x340));
      in_R96 = *(undefined4 *)(iVar6 + 0x3c0);
      Nop();
      iVar5 = iVar4 * _UNK_constmem_0000017c + iVar5;
      BarrierSync(fVar1);
    } while (bVar11);
  }
  if (_UNK_constmem_00000178 <= iVar2) {
    return;
  }
  Hfma2(0,in_R96,fVar1);
  Nop();
  return;
}

