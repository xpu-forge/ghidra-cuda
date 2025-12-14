// program: matmul_sm80.cubin
// language: SASS:LE:64:sm_80
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000020 */
/* WARNING: Removing unreachable block (global,0x00000150) */
/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x00000220) */
/* WARNING: Removing unreachable block (global,0x000006a0) */
/* WARNING: Removing unreachable block (global,0x00000200) */
/* WARNING: Removing unreachable block (global,0x000006b0) */
/* WARNING: Removing unreachable block (global,0x000006d0) */
/* WARNING: Removing unreachable block (global,0x000006c0) */
/* WARNING: Removing unreachable block (global,0x00000950) */
/* WARNING: Removing unreachable block (global,0x00000970) */
/* WARNING: Removing unreachable block (global,0x00000af0) */
/* WARNING: Removing unreachable block (global,0x00000960) */
/* WARNING: Removing unreachable block (global,0x00000b00) */
/* WARNING: Removing unreachable block (global,0x00000b20) */
/* WARNING: Removing unreachable block (global,0x00000b70) */
/* WARNING: Removing unreachable block (global,0x00000bf0) */
/* WARNING: Removing unreachable block (global,0x00000b10) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  int iVar1;
  int in_threadIdx_x;
  int in_threadIdx_y;
  int in_blockIdx_x;
  int in_blockIdx_y;
  Nop();
  iVar1 = in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x;
  if (_UNK_constmem_00000178 <= in_blockIdx_y * _UNK_constmem_00000004 + in_threadIdx_y) {
    return;
  }
  Nop();
  Hfma2(0,iVar1,iVar1);
  Nop();
  Nop();
  Nop();
  Nop();
  return;
}

