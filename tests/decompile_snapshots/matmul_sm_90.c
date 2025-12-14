// program: matmul_sm_90.cubin
// language: SASS:LE:64:sm_90
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000018 */
/* WARNING: Instruction at (global,0x00000128) overlaps instruction at (global,0x00000120)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Removing unreachable block (global,0x00000120) */
/* WARNING: Removing unreachable block (global,0x00000170) */
/* WARNING: Removing unreachable block (global,0x00000188) */
/* WARNING: Removing unreachable block (global,0x00000180) */
/* WARNING: Removing unreachable block (global,0x000001f0) */
/* WARNING: Removing unreachable block (global,0x00000204) */
/* WARNING: Removing unreachable block (global,0x00000200) */
/* WARNING: Removing unreachable block (global,0x00000220) */
/* WARNING: Removing unreachable block (global,0x00000234) */
/* WARNING: Removing unreachable block (global,0x00000230) */
/* WARNING: Removing unreachable block (global,0x000006c0) */
/* WARNING: Removing unreachable block (global,0x000006c8) */
/* WARNING: Removing unreachable block (global,0x000006d0) */
/* WARNING: Removing unreachable block (global,0x000006e0) */
/* WARNING: Removing unreachable block (global,0x000006f0) */
/* WARNING: Removing unreachable block (global,0x00000980) */
/* WARNING: Removing unreachable block (global,0x00000990) */
/* WARNING: Removing unreachable block (global,0x00000b10) */
/* WARNING: Removing unreachable block (global,0x00000b1c) */
/* WARNING: Removing unreachable block (global,0x00000b20) */
/* WARNING: Removing unreachable block (global,0x00000b30) */
/* WARNING: Removing unreachable block (global,0x00000b40) */
/* WARNING: Removing unreachable block (global,0x00000c40) */
/* WARNING: Removing unreachable block (global,0x00000c4c) */
/* WARNING: Removing unreachable block (global,0x00000c50) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  char in_P0;
  Nop();
  Nop();
  if (in_P0 != '\0') {
    return;
  }
  Nop();
  Hfma2(0,_UNK_constmem_00000000,_UNK_constmem_00000000);
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

