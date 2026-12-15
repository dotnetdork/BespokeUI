// BespokeUI: Superheroes theme, the intro (8 bars at 84 BPM, about 23 s, played once).
// The harp pattern alone, very soft, then the low strings, then the chords; a quiet
// timpani roll on the last bar hands over to the loop. Original music. Synths + VCSL (CC0).
setcpm(21)
// one bar each: the harp pattern, the string chords, the bass
const harp = "<[d3 a3 d4 a3 f#4 a3 d4 a3] [d3 b3 d4 b3 g4 b3 d4 b3] [d3 a3 d4 a3 f#4 a3 d4 a3] [d3 b3 d4 b3 g4 b3 d4 b3] [b2 f#3 b3 f#3 d4 f#3 b3 f#3] [g2 d3 g3 d3 b3 d3 g3 d3] [a2 e3 a3 e3 d4 e3 a3 e3] [a2 e3 a3 e3 c#4 e3 a3 e3]>"
const pad = "<[a3,d4,f#4] [b3,d4,g4] [a3,d4,f#4] [b3,d4,g4] [f#3,b3,d4] [d3,g3,b3] [e3,a3,d4] [e3,a3,c#4]>"
const bass = "<d2 d2 d2 d2 b1 g1 a1 a1>"
stack(
  note(harp).s("harp").gain("<.22 .28 .34 .4 .44 .47 .5 .5>").velocity("[1 .75 .85 .75 .9 .75 .85 .75]").pan(.6),
  note(bass).s("sawtooth").lpf(300).attack(1.5).release(2).gain("<0 0 .08 .12 .15 .17 .18 .18>"),
  note(pad).s("sawtooth").lpf("<500 500 550 600 650 700 750 800>").attack(1.5).release(2.5).vib("4:.08")
    .gain("<0 0 0 0 .05 .07 .08 .08>").pan(.35),
  note("<~ ~ [~ ~ a5 ~] ~ ~ [~ ~ d6 ~] ~ ~>").s("glockenspiel").gain(.14).pan(.75),
  note("<~ ~ ~ ~ ~ ~ ~ [~ a1@3]>").s("timpani_roll").gain(.2)
).room(.5).roomsize(6)
