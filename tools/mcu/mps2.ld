/* QEMU MPS2 (AN385/AN386): ZBT SRAM 0x00000000 (4 MB) for code + data, SSRAM 0x20000000 (4 MB) for stack and heap. */
MEMORY { ZBT (rwx) : ORIGIN = 0x00000000, LENGTH = 4M  RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 4M }
ENTRY(_start)
SECTIONS {
  .text : { KEEP(*(.vectors)) *(.text*) *(.rodata*) KEEP(*(.init)) KEEP(*(.fini)) . = ALIGN(4); } > ZBT
  .ARM.exidx : { *(.ARM.exidx*) } > ZBT
  .init_array : { PROVIDE_HIDDEN(__init_array_start = .); KEEP(*(SORT(.init_array.*))) KEEP(*(.init_array)) PROVIDE_HIDDEN(__init_array_end = .); } > ZBT
  .fini_array : { PROVIDE_HIDDEN(__fini_array_start = .); KEEP(*(.fini_array)) PROVIDE_HIDDEN(__fini_array_end = .); } > ZBT
  .data : { *(.data*) . = ALIGN(4); } > ZBT
  .bss (NOLOAD) : { __bss_start__ = .; *(.bss*) *(COMMON) . = ALIGN(4); __bss_end__ = .; } > ZBT
  end = .; PROVIDE(_end = .); PROVIDE(__end__ = .);
  __stack_top = ORIGIN(RAM) + LENGTH(RAM);
  PROVIDE(__stack = __stack_top);
  PROVIDE(__heap_limit = ORIGIN(RAM) + LENGTH(RAM) - 512K);
}
