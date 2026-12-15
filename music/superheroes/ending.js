// BespokeUI: Superheroes theme, the ending (6 bars at 84 BPM, played once after the loop).
// The harp slows to half and then single notes, the horn remembers the start of its tune,
// and it settles on a soft D chord with one last bell. Original music. Synths + VCSL (CC0).
setcpm(21)
// one bar each: the harp pattern, the string chords, the bass
const harp = "<[d3 a3 d4 a3 f#4 a3 d4 a3] [d3 b3 d4 b3 g4 b3 d4 b3] [bb2 bb3 d4 bb3] [c3 c4 e4 c4] [d3 f#4] [d3]>"
const pad = "<[a3,d4,f#4] [b3,d4,g4] [f3,bb3,d4] [g3,c4,e4] [a3,d4,f#4] [a3,d4,f#4]>"
const bass = "<d2 d2 bb1 c2 d2 d2>"
stack(
  note(harp).s("harp").gain("<.45 .4 .35 .3 .26 .22>").pan(.6),
  note(bass).s("sawtooth").lpf(280).attack(.6).release(3).gain("<.18 .16 .14 .12 .1 .07>"),
  note(pad).s("sawtooth").lpf("<900 820 740 660 560 460>").attack(1.2).release(3.5).vib("4:.08")
    .gain("<.09 .085 .08 .07 .06 .045>").pan(.35),
  note("<~ [d4@2 a4@6] ~ [g4@4 e4@4] f#4 ~>").s("sawtooth").lpf(480).lpenv(1.4).lpa(.3).lpd(.9).lps(.5)
    .attack(.2).release(1.5).vib("4.5:.1").gain("<0 .24 0 .2 .16 0>").pan(.45),
  note("<~ ~ ~ ~ d2 ~>").s("timpani").gain(.25),
  note("<~ ~ ~ ~ ~ [d6 ~ ~ ~]>").s("glockenspiel").gain(.14).pan(.75)
).room(.5).roomsize(6)
