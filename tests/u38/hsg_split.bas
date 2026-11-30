; D-2.0b picture check (tests/u38_hsg_split.py): TSB.HSG split screen, graphics (red) on text rows 10-19
10 graphics
20 poke 53280,6:poke 53281,6:print chr$(147)
30 \h
40 for i=49152 to 50151:poke i,2:next
50 \is,10,20:\i1
60 goto 60
