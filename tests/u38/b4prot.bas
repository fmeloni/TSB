; B4.4 (decision 3b): Ultra memory protection. tests/u38_b4.py checks the screen (expected lines in the test).
10 if a=0 then a=1:load"b4mc",8,1
20 on error:goto 900
30 poke 828,0:poke 829,0:sys 40960:sys 40976:print "mc";peek(828);peek(829)
40 x=mempeek(40970):print "load res";x
50 poke 41019,1
60 mem reserve 2048:poke 41019,7:print "reserved";mempeek(41019)
70 d!poke 41020,515:print "dpoke";mempeek(41020);mempeek(41021)
80 mem reserve 0:sys 40976
85 poke 41019,1
90 x=mempeek(41019)
95 d!poke 41020,1
96 d!poke 40959,1
100 poke 56,128:clr:poke 32768,9:print "ram8000";peek(32768)
110 print "rom";peek(40960)
120 end
900 print "err";errn;"line";errln:resume next
