#!/usr/bin/env python3
"""Turns the Strudel renders into the launcher's three music files.

    py -I make-files.py <renders folder> launcher/music/superheroes

The renders folder holds raw-intro.wav, raw-loop.wav and raw-ending.wav, each exported
from strudel.cc (Export, 48000 Hz) with a few silent bars after the music so the reverb
can ring out (see README.md). Out come intro.wav, loop.wav and ending.wav: mono, 24 kHz,
16-bit. Needs numpy.
"""
import sys
import wave
import numpy as np

SR = 48000
BAR = 60 / 21          # setcpm(21): one bar per cycle
LOOP_BARS = 16
INTRO_BARS = 8       # the loop takes over after these (SOUNDS.heroic.intro in the launcher)


def read(path):
    w = wave.open(path, 'rb')
    a = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float64) / 32768
    return a.reshape(-1, w.getnchannels()).mean(axis=1)


def trim(a):
    """Cuts the silence after the music, a tenth of a second at a time."""
    k = len(a)
    while k > SR and np.abs(a[k - SR // 10:k]).max() < 10 ** (-70 / 20):
        k -= SR // 10
    return a[:k]


def main(src, out):
    intro, loop, ending = (read('%s/raw-%s.wav' % (src, n)) for n in ('intro', 'loop', 'ending'))
    # The loop's last bar rings on past its end: that tail is added onto its start, so it
    # repeats without a seam, and onto the ending's start, since the ending follows it.
    n = int(round(LOOP_BARS * BAR * SR))
    body, tail = loop[:n].copy(), loop[n:]
    body[:len(tail)] += tail
    ending = ending.copy()
    ending[:len(tail)] += tail
    # The loop starts while the intro's own tail still rings, and the first time round it
    # would bring the loop's tail too: twice the echo for a second or two. So that tail is
    # taken back out of the intro where the loop comes in, and together they play the
    # intro's real tail over a clean loop start.
    hand = int(round(INTRO_BARS * BAR * SR))
    intro = np.concatenate([intro, np.zeros(max(0, hand + len(tail) - len(intro)))])
    intro[hand:hand + len(tail)] -= tail
    intro, ending = trim(intro), trim(ending)
    # One gain for all three, so the loop sits at -20 dBFS rms and the parts keep their balance.
    g = 10 ** (-20 / 20) / np.sqrt((body ** 2).mean())
    peak = max(np.abs(x).max() for x in (intro, body, ending)) * g
    if peak > .89:
        g *= .89 / peak
    # Half the rate: a windowed-sinc low-pass at 10.5 kHz, then every second sample.
    k = np.arange(-48, 49)
    h = np.sinc(2 * 10500 / SR * k) * np.hamming(len(k))
    h /= h.sum()
    for name, a in (('intro', intro), ('loop', body), ('ending', ending)):
        if name == 'loop':  # filtered around the wrap, so the seam stays clean
            y = np.convolve(np.concatenate([a[-48:], a, a[:48]]), h, 'valid')
        else:
            y = np.convolve(a, h, 'same')
        y = np.clip(np.round(y[::2] * g * 32767), -32768, 32767).astype('<i2')
        w = wave.open('%s/%s.wav' % (out, name), 'wb')
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR // 2)
        w.writeframes(y.tobytes())
        w.close()
        rms = np.sqrt((y.astype(float) ** 2).mean()) / 32768
        print('%-6s %6.2f s  rms %5.1f dB  peak %5.1f dB' % (
            name, len(y) / (SR / 2), 20 * np.log10(rms), 20 * np.log10(np.abs(y).max() / 32768)))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
