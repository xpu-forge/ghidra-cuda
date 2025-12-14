// program: branch_heavy_sm_89.cubin
// language: SASS:LE:64:sm_89
// functions: 1

// === branch_heavy ===

/* WARNING: Removing unreachable block (global,0x00000110) */
/* WARNING: Removing unreachable block (global,0x00000120) */
/* WARNING: Removing unreachable block (global,0x00000170) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x00000210) */
/* WARNING: Removing unreachable block (global,0x00000200) */
/* WARNING: Removing unreachable block (global,0x00000130) */
/* WARNING: Removing unreachable block (global,0x00000150) */
/* WARNING: Removing unreachable block (global,0x00000140) */
/* WARNING: Removing unreachable block (global,0x000002a0) */
/* WARNING: Removing unreachable block (global,0x000001c0) */
/* WARNING: Removing unreachable block (global,0x00000250) */
/* WARNING: Removing unreachable block (global,0x00000260) */
/* WARNING: Removing unreachable block (global,0x000002c0) */
/* WARNING: Removing unreachable block (global,0x000000e0) */
/* WARNING: Removing unreachable block (global,0x000001b0) */
/* WARNING: Removing unreachable block (global,0x000001d0) */
/* WARNING: Removing unreachable block (global,0x00000230) */
/* WARNING: Removing unreachable block (global,0x00000270) */
/* WARNING: Removing unreachable block (global,0x00000280) */
/* WARNING: Removing unreachable block (global,0x000004a0) */
/* WARNING: Removing unreachable block (global,0x00000510) */
/* WARNING: Removing unreachable block (global,0x00000590) */
/* WARNING: Removing unreachable block (global,0x000005a0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* branch_heavy(int const*, int*, int) */
void branch_heavy(void)
{
  char in_P1;
  int in_threadIdx_x;
  int in_blockIdx_x;
  if (_UNK_constmem_00000170 <= in_blockIdx_x * _UNK_constmem_00000000 + in_threadIdx_x) {
    return;
  }
  BarrierSync(0x230);
  Nop();
  Nop();
  Nop();
  BarrierSync(0);
  Nop();
  BarrierSync(0x160);
  Nop();
  Nop();
  if (in_P1 != '\0') {
    Nop();
    Nop();
    if (in_P1 != '\0') {
      Nop();
    }
  }
  BarrierSync(0);
  Nop();
  BarrierSync(0xa0);
  Nop();
  Nop();
  do {
    Nop();
    Nop();
    Nop();
  } while( true );
}

