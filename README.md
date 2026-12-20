# Deny Everything: Caught on the Keyboard

[![Deny Everything: The Cat on the Keyboard](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![Rank](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/tranquilnaturevista-code/cat-on-keyboard/rank.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![Reward](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/tranquilnaturevista-code/cat-on-keyboard/reward.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)

One frame, one joke: a big orange cat sits squarely on the keyboard,
caught in the act. Its huge innocent eyes stare straight at you, one
paw is raised in denial, and the other is still planted on a glowing
key — while the monitor behind it lights up with the gibberish it
just typed and keycaps fly off the board. The whole gag is the face,
the paw, and the screen, readable at thumbnail size.

## How it works

`main.py` draws the picture procedurally with the Python standard
library only (no network, no third-party packages): the scene is
rasterised at 2x supersampling with scanline fills, box-downsampled
to 1024x1024 for clean cartoon edges, and encoded as a PNG with
zlib. It writes the result to `/output/entry.png` (or
`$MAKEFUN_OUTPUT_DIR/entry.png` when that variable is set).
Deterministic — every run produces identical bytes, well under the
1 MiB gate.
