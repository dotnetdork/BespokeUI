// BespokeUI: Superheroes theme, the main loop (16 bars at 84 BPM, about 46 s). Original music.
// Calm underneath, with a steady harp pattern for motion. The horn takes the tune in the
// middle, and one lift near the end (Bb to C to D, a timpani roll, high strings and a soft
// cymbal) rises a few dB without getting loud. Then it settles so the next round starts soft.
// Synths + VCSL samples (CC0).
setcpm(21)
// one bar each: the harp pattern, the string chords, the bass
const harp = "<[d3 a3 d4 a3 f#4 a3 d4 a3] [d3 b3 d4 b3 g4 b3 d4 b3] [b2 f#3 b3 f#3 d4 f#3 b3 f#3] [g2 d3 g3 d3 b3 d3 g3 d3] [d3 a3 d4 a3 f#4 a3 d4 a3] [c#3 a3 c#4 a3 e4 a3 c#4 a3] [b2 f#3 b3 f#3 d4 f#3 b3 f#3] [g2 d3 g3 d3 b3 d3 g3 d3] [e3 b3 e4 b3 g4 b3 e4 b3] [b2 d3 g3 d3 b3 d3 g3 d3] [a2 e3 a3 e3 c#4 e3 a3 e3] [a2 e3 a3 e3 d4 e3 a3 e3] [bb2 f3 bb3 f3 d4 f3 bb3 f3] [c3 g3 c4 g3 e4 g3 c4 g3] [d3 a3 d4 a3 f#4 a3 d4 a3] [a2 e3 a3 e3 c#4 e3 a3 e3]>"
const pad = "<[a3,d4,f#4] [b3,d4,g4] [f#3,b3,d4] [d3,g3,b3] [a3,d4,f#4] [a3,c#4,e4] [f#3,b3,d4] [d3,g3,b3] [b3,e4,g4] [d3,g3,b3] [e3,a3,c#4] [e3,a3,d4] [f3,bb3,d4] [g3,c4,e4] [a3,d4,f#4] [e3,a3,c#4]>"
const bass = "<d2 d2 b1 g1 d2 c#2 b1 g1 e2 b1 a1 a1 bb1 c2 d2 a1>"
const lift = "<.7 .72 .75 .78 .84 .86 .88 .9 .93 .95 .97 1 1.08 1.14 1.2 .82>"
const tune = "<~ ~ ~ ~ [d4@2 a4@4 g4 f#4] [e4@6 ~@2] [d4@2 b4@4 a4 f#4] [g4@6 ~ d4] [e4@2 b4@3 a4 g4 e4] [d4@4 g4@2 a4@2] a4 [~@4 a3 d4 e4 a4] [bb4@6 a4 f4] [g4@4 c5@4] a4 ~>"
stack(
  note(harp).s("harp").gain("[.5 .38 .43 .38 .45 .38 .43 .38]").velocity(lift).pan(.6),
  note(bass).s("sawtooth").lpf(300).attack(.6).release(2).gain(.2).velocity(lift),
  note(pad).s("sawtooth").lpf("<800 800 820 850 900 900 950 950 1000 1000 1050 1050 1150 1250 1350 900>")
    .attack(1.2).release(2.5).vib("4:.08").gain(.1).velocity(lift).pan(.35),
  note(pad).add(note(12)).s("triangle").attack(1.5).release(2.5).pan(.7)
    .gain("<0 0 0 0 0 0 0 0 .03 .03 .04 .04 .06 .07 .08 0>"),
  note(tune).s("sawtooth").lpf(560).lpenv(1.6).lpa(.25).lpd(.8).lps(.5)
    .attack(.12).release(1).vib("4.5:.1").gain(.3).velocity(lift).pan(.45),
  // a soft heartbeat from the middle on, then the lift's timpani, roll and cymbal
  s("<~ ~ ~ ~ [tom_mallet ~ tom_mallet ~]!10 ~ ~>").n(2).lpf(900).gain(.16),
  note("<~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ bb1 c2 d2 ~>").s("timpani").gain(.4),
  note("<~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ [~ ~ a1@2] ~ ~ ~ ~>").s("timpani_roll").gain(.22),
  s("<~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ sus_cymbal ~>").lpf(5000).gain(.12),
  note("<[~ f#5 ~ a5] ~ [~ d5 ~ f#5] ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ ~ [d5 ~ a5 ~] ~>").s("glockenspiel").gain(.16).pan(.75)
).room(.5).roomsize(6)
