// program: branch_heavy_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === branch_heavy ===

/* WARNING: Instruction at (global,0x0000052c) overlaps instruction at (global,0x00000520)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Removing unreachable block (global,0x000004c0) */
/* WARNING: Removing unreachable block (global,0x00000220) */
/* WARNING: Removing unreachable block (global,0x00000100) */
/* WARNING: Removing unreachable block (global,0x00000160) */
/* WARNING: Removing unreachable block (global,0x000001e0) */
/* WARNING: Removing unreachable block (global,0x000004a0) */
/* WARNING: Removing unreachable block (global,0x00000530) */
/* WARNING: Removing unreachable block (global,0x000005c0) */
/* WARNING: Removing unreachable block (global,0x000005d0) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* branch_heavy(int const*, int*, int) */
undefined4 branch_heavy(void)
{
  char in_P0;
  undefined4 in_threadIdx_x;
  Nop();
  if (in_P0 != '\0') {
    return in_threadIdx_x;
  }
  BarrierSync(0x230);
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  BarrierSync(0);
  Nop();
  BarrierSync(0x160);
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  BarrierSync(0);
  BarrierSync(0xa0);
  Nop();
  Nop();
  Nop();
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

