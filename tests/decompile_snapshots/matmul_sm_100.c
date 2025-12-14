// program: matmul_sm_100.cubin
// language: SASS:LE:64:sm_100
// functions: 1

// === matmul ===

/* WARNING (jumptable): Heritage AFTER dead removal. Revisit: 0x00000008 */
/* WARNING: Instruction at (global,0x00000144) overlaps instruction at (global,0x00000140)
    */
/* WARNING: Control flow encountered bad instruction data */
/* WARNING: Removing unreachable block (global,0x00000590) */
/* WARNING: Removing unreachable block (global,0x000005d0) */
/* WARNING: Removing unreachable block (global,0x000005e0) */
/* WARNING: Removing unreachable block (global,0x00000860) */
/* WARNING: Removing unreachable block (global,0x00000870) */
/* WARNING: Removing unreachable block (global,0x000008d0) */
/* WARNING: Removing unreachable block (global,0x000008e0) */
/* WARNING: Removing unreachable block (global,0x000008f0) */
/* WARNING: Removing unreachable block (global,0x00000900) */
/* WARNING: Removing unreachable block (global,0x00000910) */
/* WARNING: Removing unreachable block (global,0x00000930) */
/* WARNING: Removing unreachable block (global,0x00000940) */
/* WARNING: Removing unreachable block (global,0x00000980) */
/* WARNING: Removing unreachable block (global,0x00000990) */
/* WARNING: Removing unreachable block (global,0x000009a0) */
/* WARNING: Removing unreachable block (global,0x000009b0) */
/* WARNING: Removing unreachable block (global,0x000009c0) */
/* WARNING: Removing unreachable block (global,0x000009e0) */
/* WARNING: Removing unreachable block (global,0x000009f0) */
/* WARNING: Removing unreachable block (global,0x00000a10) */
/* WARNING: Removing unreachable block (global,0x00000a20) */
/* WARNING: Removing unreachable block (global,0x00000a30) */
/* WARNING: Removing unreachable block (global,0x00000a40) */
/* WARNING: Removing unreachable block (global,0x00000a50) */
/* WARNING: Removing unreachable block (global,0x00000a60) */
/* WARNING: Removing unreachable block (global,0x00000a70) */
/* WARNING: Removing unreachable block (global,0x00000a80) */
/* WARNING: Removing unreachable block (global,0x00000a90) */
/* WARNING: Removing unreachable block (global,0x00000aa0) */
/* WARNING: Removing unreachable block (global,0x00000ab0) */
/* WARNING: Removing unreachable block (global,0x00000ac0) */
/* WARNING: Removing unreachable block (global,0x00000ae0) */
/* WARNING: Removing unreachable block (global,0x00000b00) */
/* WARNING: Removing unreachable block (global,0x00000b10) */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */
/* WARNING: Restarted to delay deadcode elimination for space: register */
/* matmul(float*, float*, float*, int) */
void matmul(void)
{
  int iVar1;
  int iVar2;
  int in_R16;
  char cVar3;
  char in_P0;
  int in_threadIdx_y;
  ReadSpecialReg(in_threadIdx_y);
  iVar1 = ReadSpecialReg(in_threadIdx_y);
  iVar1 = _UNK_constmem_00000000 * iVar1 + in_threadIdx_y;
  Nop();
  if (in_P0 != '\0') {
    return;
  }
  Hfma2(0,iVar1,iVar1);
  cVar3 = Plop3(iVar1,iVar1,iVar1);
  if (cVar3 == '\0') {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  Nop();
  Nop();
  Nop();
  Nop();
  Nop();
  Hfma2(0,iVar1,iVar1);
  iVar2 = Hfma2(0,iVar1,iVar1);
  Nop();
  Hfma2(0,(_UNK_constmem_00000000 * (_UNK_constmem_00000000 * in_R16 + iVar1) + iVar1) * iVar2 +
          _UNK_constmem_00000000,iVar1);
  Nop();
  Nop();
  Nop();
  Nop();
  if (cVar3 != '\0') {
                    /* WARNING: Bad instruction - Truncating control flow here */
    halt_baddata();
  }
  Nop();
                    /* WARNING: Bad instruction - Truncating control flow here */
  halt_baddata();
}

