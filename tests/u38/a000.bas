; B3 point 6: LOAD"A000",8,1 (machine code to $A000), run with SYS while TSB's IRQ (FLASH) and CIA 2 NMIs run;
; POKE into $A000-$BFFF and MEMPEEK back. tests/u38_ultra_ram.py checks the screen and memory. B4: LOAD reserves the
; code's bytes, MEM RESERVE 8192 the rest (decision 3b: beyond the reservation POKE/MEMPEEK stop with an error).
10 if a=0 then a=1:load"a000",8,1
15 mem reserve 8192:rem b4: all of $a000-$bfff (the load reserved only the code's bytes)
20 for i=0 to 11:read d:poke 828+i,d:next
30 print chr$(147);"ultra ram":flash 7,10
40 sys 828
50 off:print "mc";mempeek($a1ff);mempeek($a1f1);mempeek($a1f3)
60 for i=0 to 255:poke $b000+i,255-i:next:s=0:for i=0 to 255:s=s+mempeek($b000+i):next
70 poke $bfff,77:poke $a000+4096,88:print "poke";s;mempeek($bfff);mempeek($b000)
80 print "basic";fre(0)<0;peek(55)+256*peek(56)
90 data 169,54,133,1,32,0,160,169,55,133,1,96
