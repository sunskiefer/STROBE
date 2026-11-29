# STROBE

Free MIDI-only hex-spiral sequencer for the Akai Force / MPC OS (VST2, ARMv7 and aarch64 builds), by L'Cronx. It has no sound engine:
it sends notes to other tracks over MIDI. The notes sit on a hexagon spiral, 12 per turn over 7 turns, each note with its own colour.
Light hexagons, zoom into a part of the spiral, and the clock plays what is lit. The idea of the spiral, the mirror axis and the tools
follows The Secret Pattern of Music's Research Lab Beta; the code and the panel are our own.

**Status: 0.6.0, tested on the Akai Force.** Tested by the author on an Akai Force, MPC OS 3.9.1 (see tested.json). Built for MPC OS 3.x.
Both builds are released, but only the ARMv7 one has run on a device (the Force). The aarch64 build for Gen2 devices is untested.

## What it does
- **HEX**: the spiral (84 hexagons). ENTER lights notes, PLAY plays them. ZOOM shows one of six parts with note names. KEY, MODE (15 scales and modes)
  and SPAN with APPLY; MIRROR (latching, across the D / G# axis: C MAJOR <-> E PHRYGIAN); 5TH left/right; SHIFT; UNDO; 12 note lamps.
- **CHORDS**: quick chord (root + MAJOR, MINOR, 7, MAJ7, M7, DIM, AUG, DIM7), diatonic chord on a degree of the key, a chord on every played note,
  PLAY STYLE (HANDS, ARP UP / DOWN / UP-DOWN, BLOCK), ARP STEP, DIRECTION (FWD, REV, BOOMERANG), CHAINED SCALES, ERASE TURNS, UNDO / REDO.
- **CLOCK**: TEMPO, GATE, VELOCITY, HUMAN, OCTAVE, CHANNEL; LENGTH; a rate per turn (x2 against x3 = polyrhythm); SYNC to the Force on or off.
  When the Force stops, STROBE stops.
- **REC / MIDI**: REC (starts the clock and PLAY touch by itself), REC PLAY, loop length and quantize, MIDI THRU; RANDOMIZE with RANDOM AMOUNT
  (always lands on something different); PADS / KEYS: a held key plays the pattern and transposes it (C3 = as lit), or gates it.
- **PRESETS**: 312 factory presets in a list, then your own saved slots (no small limit), then an empty slot to save into.

## At a glance
| | |
|---|---|
| Type | MIDI-only sequencer / note entry, VST2 for MPC OS (no audio) |
| Devices | Akai Force and first-generation MPCs (armv7); Gen2 devices (aarch64, untested) |
| MPC OS | 3.x |
| Pages | HEX, CHORDS, CLOCK, REC / MIDI, PRESETS |
| Notes | 84 hexagons: 7 turns x 12 notes, one colour per note |
| Scales and modes | 15, in any key |
| Chords | 8 types, diatonic chords, chord on every note |
| Play styles | Hands (polyrhythm), arpeggio up / down / up-down, block, boomerang, chained scales |
| Recording | Loop of 1 to 8 bars, quantize, overdub, up to 512 notes |
| Presets | 312 factory + your own slots |
| MIDI out | Own port "STROBE / MIDI Out", channel 1 to 16 |
| Vendor / licence | L'Cronx, PolyForm Noncommercial 1.0.0 (free, not for sale) |

Full manual: [docs/USER_GUIDE.md](docs/USER_GUIDE.md). Changes: [CHANGELOG.md](CHANGELOG.md). Tips: [ko-fi.com/lcronx](https://ko-fi.com/lcronx).

## MIDI output
MPC OS ignores MIDI that a plugin sends out, so STROBE opens its own MIDI port, **STROBE / MIDI Out**. In MPC, open Preferences > MIDI and
enable **Track** on that port, then choose it as the input of the tracks you want to play. See the [user guide](docs/USER_GUIDE.md).

## Install
Download from the releases, unzip, and follow `INSTALL.md` inside (needs root shell access):
- `STROBE-0.6.0-mpc-armv7.zip`: Akai Force and the other first-generation devices. **Tested on a Force, MPC OS 3.9.1.**
- `STROBE-0.6.0-mpc-aarch64.zip`: Gen2 devices (64-bit). Not tested on a Gen2 device.

The zips are the portable plugin-folder layout and carry `plugin.json`, the folder format MPC OS 3.10.1 and later list plugins from.

## Build
`tools/gen_params.py`, `tools/gen_presets.py` and `tools/gen_skin.py` generate the parameters, presets and skin from `tools/strobe_spec.py`;
`build.sh` compiles the engine and links it with the wrapper from [mpc-vst-plugins](https://github.com/open-mpc/mpc-vst-plugins)
(zig cc, glibc 2.31) for armv7 and aarch64. The panel layout is `skin/layout.conf`, with a numbered overlay and control table in `skin/layout_map/`.

## Licence
PolyForm Noncommercial 1.0.0: free to use, source public, not for sale. The wrapper it links against belongs to its authors under its own licence.

## Pictures
![HEX](docs/img/hex_overview.png)
![Zoom select](docs/img/hex_zoom_select.png)
![Zoomed part](docs/img/hex_part1.png)
![CHORDS](docs/img/chords.png)
![CLOCK](docs/img/clock.png)
![REC / MIDI](docs/img/rec_midi.png)
![PRESETS](docs/img/presets.png)

(Skin previews: live values, names and knobs are drawn by MPC on the device; the CHORDS and PRESETS pictures have sample text filled in.)
