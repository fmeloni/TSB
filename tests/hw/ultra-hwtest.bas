; B4.6: TSB Ultra hardware test (Fafa, 29 Nov). Built into tests/hw/ultra-hwtest.d64 by tests/hw/build.py (the
; DATA line @RASTER@ is the code of tests/hw/raster.a). LOAD"ULTRA-HWTEST",8 and RUN right after the start-up
; screen (the test reads rows 1, 3 and 4 of it). One PASS/FAIL line per check, then the summary. tests/u38_hwtest.py
; runs it in VICE on the 8 test machines and compares the screen with tests/golden/hwtest/<machine>.txt.
10 dim r$(2),w(2):w(0)=1:w(1)=3:w(2)=4:for r=0 to 2:a=1024+40*w(r):r$(r)=""
20 for i=0 to 39:c=peek(a+i):if c>64 and c<91 then c=c+128
25 if c<32 then c=c+64
30 r$(r)=r$(r)+chr$(c):next:next
40 print chr$(147);"tsb ultra hardware test 1.2":p=0:f=0
50 v$="ntsc":if peek(678) then v$="pal"
60 for i=0 to 25:read d:poke 828+i,d:next:sys 828:m=256+peek(251)+1
70 c$="6569":if m=263 then c$="6567r8"
80 if m=262 then c$="6567r56a"
90 print "video ";v$;",";m;"lines, ";c$
100 k$="stock":j$="":for i=0 to 7:j$=j$+chr$(peek(58492+i)):next:if j$="jiffydos" then k$="jiffydos"
110 print "kernal ";k$
200 n$="basic bytes free 38911":b=peek(55)+256*peek(56)-peek(43)-256*peek(44):t=(b=38911):x$=str$(b):gosub 9000
210 n$="start-up screen":if place("TSB ULTRA",r$(0))=0 then print "skip ";n$;" (not on screen)":goto 300
220 s$="     *** COMMODORE 64 TSB ULTRA ***":t=left$(r$(0),len(s$))=s$
230 s$=" 64K RAM SYSTEM 38911 BASIC BYTES FREE":t=t and left$(r$(1),len(s$))=s$
240 s$="      8192 ULTRA MEMORY BYTES FREE":t=t and left$(r$(2),len(s$))=s$:x$="":gosub 9000
300 on error:goto 8000
305 rem (tsb's resume next goes on at the next line: each statement that errors stands at a line end)
310 n$="ultra memory 8192 bytes":e=0:poke 40960,1
315 z=e
320 mem reserve 8192:k=0:for a=40960 to 49151 step 32:poke a,a-256*int(a/256):next
330 for a=40960 to 49151 step 32:if mempeek(a)<>a-256*int(a/256) then k=k+1
340 next:t=(z=46 and k=0):x$=str$(z)+str$(k):gosub 9000
400 n$="sys into ultra memory":for i=0 to 3:read d:poke 40960+i,d:next:poke 40970,0:sys 40960
410 t=(mempeek(40970)=1):x$="":gosub 9000
500 n$="?illegal ultra access error":mem reserve 16:c=0
510 e=0:poke 41076,1
511 c=c-(e=46):e=0:x=mempeek(41000)
512 c=c-(e=46):e=0:sys 41000
513 c=c-(e=46):e=0:d!poke 41000,1
514 c=c-(e=46):e=0:poke 40965,9
515 c=c-(e=0):mem reserve 0:e=0:poke 40960,1
516 c=c-(e=46):e=0:d!poke 40959,1
517 c=c-(e=46):e=0:mem reserve 9000
518 c=c-(e=14):t=(c=8):x$=str$(c):gosub 9000
600 n$="peek reads the basic rom":t=(peek(40960)=148):x$=str$(peek(40960)):gosub 9000
610 n$="ram under the kernal":poke 57344,85:t=(mempeek(57344)=85):x$="":gosub 9000
700 n$="tsb functions":t=(exor(255,15)=240 and mod(17,5)=2 and div(17,5)=3 and frac(3.75)=.75)
710 t=t and $ff=255 and %10100000=160 and nrm("$1f")=31 and $$255="ff"
720 t=t and dup("ab",4)="abababab" and place("lo","hello")=4:x$="":gosub 9000
800 n$="tsb structures":i=0:repeat:i=i+1:until i=4:t=(i=4)
810 i=0:loop:i=i+1:exit if i>6:end loop:t=t and i=7
820 q=0:exec hw1:t=t and q=1
830 if i=7 then j=1:else j=2
840 t=t and j=1:x$="":gosub 9000
850 n$="d!poke, d!peek, mempeek":d!poke 828,4660
860 t=(d!peek(828)=4660 and peek(828)=52 and mempeek(828)=52):x$="":gosub 9000
900 n$="hires plot and test":hires 1,0:plot 11,11,1:a=test(11,11):b=test(12,12):nrm
910 t=(a<>b):x$=str$(a)+str$(b):gosub 9000
990 no error
1000 print "summary:";p;"pass";f;"fail"
1010 if f=0 then print "all checks passed"
1020 end
8000 e=errn:resume next
9000 if t then print "pass ";n$:p=p+1:return
9010 print "fail ";n$;x$:f=f+1:return
9500 proc hw1
9510 q=1
9520 end proc
9800 @RASTER@
9810 data 238,10,160,96
