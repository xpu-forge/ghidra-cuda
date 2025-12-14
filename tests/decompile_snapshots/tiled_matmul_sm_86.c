// program: tiled_matmul_sm_86.cubin
// language: SASS:LE:64:sm_86
// functions: 1

// === tiled_matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000020 */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* tiled_matmul(float const*, float const*, float*, int, int, int) */
void tiled_matmul(void)
{
  float fVar1;
  int iVar2;
  float *pfVar3;
  int iVar4;
  undefined4 in_R8;
  float *pfVar5;
  undefined4 in_R9;
  float fVar6;
  int iVar7;
  float *pfVar8;
  float in_R27;
  uint in_R31;
  int in_R96;
  bool bVar9;
  char in_P1;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  pfVar5 = (float *)CONCAT44(in_R9,in_R8);
  Nop();
  Nop();
  Nop();
  fVar1 = (float)(in_blockIdx_x + in_threadIdx_x);
  iVar2 = in_blockIdx_y + in_threadIdx_y;
  if (in_P1 != '\0') {
    Nop();
    Nop();
    iVar7 = in_blockIdx_x + in_threadIdx_y * _UNK_constmem_0000017c + in_threadIdx_x;
    pfVar8 = (float *)(in_threadIdx_x * _UNK_constmem_00000000 +
                      in_threadIdx_y * _UNK_constmem_00000000);
    pfVar3 = (float *)CONCAT44((int)(((ulong)(uint)fVar1 << 0x20) >> (in_R31 & 0x1f)) + in_R96,fVar1
                              );
    do {
      bVar9 = (int)fVar1 < _UNK_constmem_0000017c;
      Nop();
      Nop();
      Nop();
      if (iVar2 < _UNK_constmem_00000178) {
        pfVar3 = (float *)((long)(iVar2 * _UNK_constmem_00000180 + in_threadIdx_x) *
                           (long)(int)pfVar3 + (ulong)_UNK_constmem_00000160);
      }
      if (bVar9) {
        pfVar5 = (float *)((long)iVar7 * (long)(int)((ulong)pfVar5 >> 0x20) +
                          (ulong)_UNK_constmem_00000168);
      }
      iVar4 = (int)((ulong)pfVar3 >> 0x20);
      fVar6 = fVar1;
      if (iVar2 < _UNK_constmem_00000178) {
        fVar6 = *pfVar3;
      }
      if (bVar9) {
        in_R27 = *pfVar5;
      }
      Nop();
      Nop();
      Nop();
      Nop();
      *pfVar8 = fVar6;
      pfVar8[0x100] = in_R27;
      BarrierSync(fVar1);
      fVar6 = *(float *)(in_threadIdx_y * _UNK_constmem_00000000 + 0x20);
      pfVar5 = (float *)CONCAT44((int)((ulong)pfVar5 >> 0x20),fVar6);
      Nop();
      iVar7 = iVar4 * _UNK_constmem_0000017c + iVar7;
      pfVar3 = (float *)CONCAT44(iVar4,*(undefined4 *)(in_threadIdx_x + (int)fVar1 + 0x3c0));
      in_R27 = *(float *)(in_threadIdx_x + (int)fVar1 + 0x200) * fVar6 + fVar1;
      BarrierSync(fVar1);
    } while (bVar9);
  }
  if (_UNK_constmem_00000178 <= iVar2) {
    return;
  }
  Nop();
  Nop();
  return;
}

