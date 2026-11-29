; Ultra B3: CIA 2 NMIs (through TSB Neo's handler) at random times while MEM copies the character ROM (port with
; CHAREN clear: $D000-$DFFF is the char ROM, the RAM core at $DF0B is not visible; the NMI entry is at $C7xx).
; (TSB Neo hangs on this program: an NMI while its KERNAL is off. The sum 75723 is TSB Neo's with fewer NMIs.)
10 poke 53280,11:poke 53281,12:poke 646,0:print chr$(14);chr$(147);"nmi char"
20 for k=1 to 40:poke 56580,rnd(1)*250:poke 56581,rnd(1)*200+20:poke 56589,129:poke 56590,25
30 mem:nrm:next:poke 56589,127
40 s=0:for i=0 to 4095 step 7:s=s+mempeek($e000+i):next:print at(2,0)"nmi char ok";s
