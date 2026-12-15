# Superheroes music

The source of the Superheroes pack's music. It's original music, written as
[Strudel](https://strudel.cc) code. Its instruments are Strudel's own synths plus
harp, timpani, glockenspiel, tom and cymbal samples from
[VCSL](https://github.com/sgossner/VCSL), which is CC0.

The launcher plays it as three files in `launcher/music/superheroes/`:

| File | Code | Plays |
|---|---|---|
| `intro.wav` | `intro.js` (8 bars) | Once, when the music starts. The loop takes over after 8 bars, while the intro's reverb is still ringing. |
| `loop.wav` | `loop.js` (16 bars) | Over and over. |
| `ending.wav` | `ending.js` (6 bars) | Once, after 50 minutes with no button pressed. It starts where the loop's current round ends. |

All three are 84 beats a minute (`setcpm(21)`, one bar per cycle), in D major.

## Making the files again

1. Open [strudel.cc](https://strudel.cc), paste one file's code, and press play once, so
   its samples load. Then stop.
2. Add a few silent bars at the end, so the reverb can ring out. Append a mask to the
   last line, after `.roomsize(6)`, with one `1` per bar and then three `0`s. For example,
   for the loop:
   `.mask("<1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0>")`.
3. Open the Export tab. Set the start to 0 and the end to the mask's length (19 for the
   loop, 11 for the intro, 9 for the ending), and the sample rate to 48000. Then export.
   Name the files `raw-loop.wav`, `raw-intro.wav` and `raw-ending.wav`.
4. Put the three files in one folder, and from the repo's top folder run:

   ```
   py -I music/superheroes/make-files.py <that folder> launcher/music/superheroes
   ```

   It folds the loop's reverb tail onto the loop's start and onto the ending's start, so
   both join without a seam, and takes that tail back out of the intro where the loop
   comes in, so the first handover doesn't get a double echo. It sets the level, and writes mono 24 kHz files to keep
   them small on the TV. It needs numpy.

If the intro's length changes, change `intro:` for `heroic` in `launcher/index.html`'s
`SOUNDS` to match.
