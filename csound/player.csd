<CsoundSynthesizer>
<CsInstruments>
sr  = 44100
ksmps = 16
0dbfs = 1.0
nchnls = 2

gihandle OSCinit 8888
gainL, gainR init 0
gaL, gaR init 0

instr 100
kOn init 0
kPitch init 60
kVol init 0
kPan init 0
kFX1 init 0
kInsnum init 0
kk OSClisten gihandle, "/test", "iffff", kInsnum, kPitch, kVol, kPan, kFX1
if kInsnum == 0 goto Over
event "i", 1, 0, 3, kPitch, kVol, kPan, kFX1, kInsnum
Over:
kInsnum = 0
kPitch = 60
kVol = 0 
kPan = 0
kFX1 = 0
endin

instr 1 ; sample player
ipitch = p4
iratio = exp(log(2) * ((ipitch - 60) / 12))
ilen = ftlen(p8)
irate = (ilen / sr) / iratio
andx line 0, irate, 1
a1 table andx, p8, 1  ; p8 - sample table number
aL = a1*p5*(1-p6)
aR = a1*p5*p6
gaL += aL * 0.25
gaR += aR * 0.25
gainL += aL * p7
gainR += aR * p7
endin

instr 10 ; MASTER
aL = gaL
aR = gaR
aL limit aL, -0.9, 0.9
aR limit aR, -0.9, 0.9
outs aL, aR
gaL = 0
gaR = 0
endin

instr 99 ; delay
abuf1 delayr 0.5
atap1 deltap 0.33
delayw gainL + atap1*0.7
abuf2 delayr 0.5
atap2 deltap 0.35
delayw gainR + atap2*0.7
gaL += atap1
gaR += atap2
gainL = 0
gainR = 0 
endin

</CsInstruments>
<CsScore>
f1 0 0 1 "kick.wav" 0 0 1
f2 0 0 1 "snare.wav" 0 0 1
f3 0 0 1 "hat.wav" 0 0 1
f4 0 0 1 "crash.wav" 0 0 1

i10 0 600 ; master bus
i99 0 600 ; fx
i100 0 600
</CsScore>
</CsoundSynthesizer>
