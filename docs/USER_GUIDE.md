# STROBE user guide (0.6.0)

STROBE is a MIDI-only sequencer and note-entry plugin for the Akai Force / MPC OS. It makes no sound of its own: it sends notes to
other tracks. This guide covers every page and control.

Contents: 1 Install · 2 Hearing it · 3 How STROBE thinks · 4 HEX page · 5 CHORDS page · 6 CLOCK page · 7 REC / MIDI page ·
8 PRESETS page · 9 Q-Links · 10 Recipes · 11 Troubleshooting · 12 What is not verified

## 1. Install
Unzip `STROBE-0.6.0-mpc-armv7.zip` (Akai Force and other first-generation devices) or `STROBE-0.6.0-mpc-aarch64.zip` (Gen2 devices) and
follow the `INSTALL.md` inside the zip: it has the scripted way (`install.sh`) and the manual way, and `uninstall.sh` removes it.
It needs MPC OS 3.x and root shell access to the device. Your saved presets live in the plugin's `user` folder, which the installer keeps on updates.

## 2. Hearing it
MPC OS ignores MIDI that a plugin sends out, so STROBE opens its own MIDI port called **STROBE / MIDI Out**.
1. Load STROBE on a plugin track.
2. In MPC go to Preferences > MIDI and enable **Track** on the port "STROBE / MIDI Out".
3. On the track that holds your instrument, choose that port as the MIDI input and turn input monitoring on.
4. Light a few hexagons and press RUN. The instrument track plays them.
The CHANNEL knob (CLOCK page) sets the MIDI channel STROBE sends on.

## 3. How STROBE thinks
- **The spiral.** 84 hexagons: 7 turns of 12 notes. The 12 notes sit like the hours of a clock, C at the top, then C#, D ... B going clockwise.
  Turn 1 is the innermost and lowest; each turn out is one octave higher.
- **Pitch.** Hexagon pitch = OCTAVE x 12 + its place on the spiral. With OCTAVE at 3 (the default), turn 1 C is MIDI note 36.
- **Colours.** Each of the 12 notes has its own colour (C red, C# rust, D orange, D# amber, E yellow, F lime, F# green, G light blue,
  G# blue, A navy, A# purple, B magenta). A lit hexagon shows its colour; an unlit one is dark.
- **Lit = plays.** The pattern is simply the set of lit hexagons. How they are played depends on PLAY STYLE (CHORDS page):
  - HANDS: one clock hand per turn sweeps round the spiral once every LENGTH and plays each lit hexagon as it passes it.
    A note's position round the circle is its moment in time: C on the beat, F# half-way through.
  - ARP UP / DOWN / UP-DOWN: the lit notes one after another, low to high, high to low, or there and back, one per ARP STEP.
  - BLOCK: all lit notes together as one chord, once per ARP STEP.
- **The mirror axis.** The dashed line runs through D and G#. MIRROR reflects every note across it: C<->E, C#<->D#, F<->B, F#<->A#, G<->A; D and G# stay.
- **The clock.** STROBE plays when RUN is on, when the Force's transport plays (with SYNC on), or while a pad/key is held (PADS / KEYS).

## 4. HEX page
The spiral is on the left, the tiles on the right. The three boxes at the top show the view, the key and mode, and the recording state.

| Control | What it does |
|---|---|
| Hexagons | In ENTER a tap lights or unlights the note. In PLAY a tap plays the note and leaves the pattern alone. |
| 12 lamps | Light in the note's colour while that note sounds. |
| RUN | Starts and stops STROBE's own clock. |
| REC, REC PLAY | Record and play the loop: see section 7. |
| ENTER / PLAY | The touch mode for the hexagons. |
| ZOOM | Shows six buttons over the spiral, one per part: C C#, D D#, E F, F# G, G# A, A# B. Pick one and that part fills the field, with each hexagon large and labelled with its note and turn (T1 to T7). Press ZOOM again to cancel. |
| ZOOM OUT | Back to the whole spiral. |
| KEY | The root note, C to B. |
| MODE | MAJOR, DORIAN, PHRYGIAN, LYDIAN, MIXOLYDIAN, MINOR, LOCRIAN, HARM MINOR, MEL MINOR, PENTA MAJ, PENTA MIN, BLUES, WHOLE TONE, DIMINISHED, CHROMATIC. |
| SPAN | Which turns APPLY and the chord tools write to: TURN 1 to TURN 7, TURNS 2-3, TURNS 3-5, ALL TURNS. |
| APPLY | Clears the pattern and lights the KEY / MODE scale on the SPAN turns. |
| MIRROR | Flips the pattern across the D / G# line and stays on (MIRRORED) until pressed again, which flips it back. The recorded loop is mirrored too, and KEY / MODE change to the mirrored name when there is one (C MAJOR becomes E PHRYGIAN). A full major scale lands on another major scale's notes (G major becomes F major; C major lands on itself), so the mirror is easiest to hear on chords, melodies and hand-entered patterns. |
| CLEAR ALL | Unlights everything. |
| 5TH left / right | Moves KEY a fifth down or up and lights the scale again. |
| UNDO | One step back (64 steps are kept; REDO is on the CHORDS page). |
| SHIFT left / right | Moves every lit note one step along the spiral (a semitone; notes pushed off either end are dropped). |
| NOW box | The last notes that sounded. |

## 5. CHORDS page
| Control | What it does |
|---|---|
| CHORD ROOT, CHORD TYPE | The quick chord: a root and MAJOR, MINOR, 7, MAJ7, M7, DIM, AUG or DIM7. |
| CHORD SET | Clears the pattern and lights the chord on the ON TURNS. |
| CHORD ADD | Lights the chord without clearing, so chords can be stacked. |
| ON TURNS | The same setting as SPAN on the HEX page. |
| DEGREE OF KEY | I to VII of the current KEY / MODE. |
| TRIAD / SEVENTH | Three or four notes for the diatonic chord. |
| DIATONIC | Clears the pattern and lights the chord the key gives on that degree (in C major: I = C major, II = D minor, V = G major, VII = B diminished). |
| CHORD ON NOTE | OFF, or a chord type: every note STROBE plays also sounds that chord, with the note as its root. It also applies to PLAY-mode taps. |
| ERASE TURNS | Unlights the ON TURNS only. |
| PLAY STYLE | HANDS, ARP UP, ARP DOWN, ARP UP-DOWN, BLOCK (section 3). |
| ARP STEP | 1/16, 1/8, 1/4, 1/2, 1 BAR: the step of the arpeggio and of BLOCK. |
| DIRECTION | FWD, REV, BOOMERANG (every other sweep runs backwards). Used by HANDS. |
| CHAINED SCALES | OFF; SHARPS (each LENGTH the pattern is played a fifth further on, through all 12 keys); FLATS MIRROR (the mirrored pattern, moved on by a fourth each time); SHARPS+MIRROR (twelve of the first, then twelve of the second). The lit hexagons do not change: the notes are moved as they are played. |
| MIRROR, UNDO, REDO, CLEAR ALL, RUN, KEY | As on the HEX page. |

The box at the top shows the quick chord (for example C MAJ7) and the key.

## 6. CLOCK page
| Control | What it does |
|---|---|
| TEMPO | 30 to 300 BPM. Used when SYNC is off, or when the Force gives no tempo. |
| GATE | 5 to 100 %: how long each note is held within its step. |
| VELOCITY | 1 to 127. |
| HUMAN | 0 to 100 %: random variation of the velocity. |
| OCTAVE | 0 to 8: moves the whole spiral by octaves. |
| CHANNEL | MIDI channel 1 to 16. |
| RUN | STROBE's own clock. |
| DIRECTION | FWD, REV, BOOMERANG. |
| LENGTH | One sweep of the hands: 1, 2, 3, 4, 6, 8, 12 or 16 beats. |
| SHIFT left / right | As on the HEX page. |
| TURN 1 to TURN 7 | The rate of each turn's hand: x1, x2, x3, x4, /2, /3, x1.5 or OFF. Different rates on different turns give polyrhythm (x2 on one turn against x3 on another is 2 against 3). OFF mutes that turn in HANDS style. |
| SYNC ON / SYNC OFF | ON: STROBE follows the Force's tempo and song position, and RUN on its own also uses the Force's tempo. OFF: STROBE uses its own TEMPO and clock, and the Force's play no longer starts it. |

**Stopping.** When the Force's transport goes from playing to stopped, RUN switches off and all notes end. An "all notes off" message to the track does the same.

## 7. REC / MIDI page
| Control | What it does |
|---|---|
| REC | Arms recording. It starts the clock if it is stopped and switches the touch mode to PLAY, so tapped hexagons, and notes played into the track from the pads or a keyboard, are recorded into a loop. Recording overdubs: each pass adds to the loop. Switching REC off puts the touch mode back and turns REC PLAY on. |
| REC PLAY | Plays the recorded loop together with the pattern. It starts the clock if needed. |
| CLEAR REC | Empties the loop. |
| MIDI THRU | Passes notes played into the track straight to STROBE's MIDI output. |
| ENTER / PLAY | The touch mode. |
| REC LENGTH | 1, 2, 4 or 8 bars. |
| QUANTIZE | OFF, 1/16, 1/8, 1/4: applied as notes are recorded. |
| RANDOMIZE | A new key (always different), a new mode (more likely at higher amounts) and a new chord root and type, and the pattern rebuilt from them: a scale stays a scale and a chord stays a chord in the new key; a hand-entered pattern moves to the new key with some notes moved. The result is never the same as before. UNDO goes back. |
| RANDOM AMOUNT | 10 %, 25 %, 50 %, 75 %, 100 %. Low stays close (a neighbouring key, the chord that belongs to the key); high goes anywhere. |
| PADS / KEYS | KEYS PLAY (default): a held pad/key plays the pattern, also with RUN off, and transposes it; C3 (note 60) plays it as lit, D3 two semitones up. KEYS GATE: the pattern sounds only while a key is held, even with the clock running. OFF: keys do not touch the pattern. |

The loop holds up to 512 notes. The box at the top shows REC with the note count, or REC WAIT if the clock is not running.

## 8. PRESETS page
- The list shows 8 rows a page: entries 001 to 312 are the factory presets (180 scales in every key, 36 POLY polyrhythm set-ups, 96 chords in ARP and BLOCK styles),
  then your own slots (USER 001, USER 002 ...), then one EMPTY: SAVE HERE row.
- **Choosing**: tap a row; the arrows beside the name step one entry; PAGE up / down move 8; Q-Link 1 scrolls.
- **LOAD** applies the selected entry and sets the touch mode to ENTER.
- **SAVE** on a user slot overwrites it. On the EMPTY row or on a factory preset it makes a new user slot; factory presets cannot be overwritten.
- **DELETE USER SLOT** removes the selected user slot.
- A preset holds: the lit hexagons, KEY, MODE, SPAN, TEMPO, GATE, VELOCITY, HUMAN, OCTAVE, LENGTH, DIRECTION, the seven turn rates, PLAY STYLE, ARP STEP,
  CHAINED SCALES and CHORD ON NOTE. It does not hold the MIDI channel, THRU, SYNC, the PADS / KEYS setting or the recorded loop.
- Slots are named automatically. They are stored in `user/presets.bin` inside the plugin folder. The whole plugin state (including the lit pattern) is also saved with the MPC project.
- MPC's own PRESET menu lists the factory presets too.

## 9. Q-Links
| Page | Q-Links |
|---|---|
| HEX | RUN, REC, REC PLAY, TOUCH, ZOOM, KEY, MODE, SPAN, 5TH left, 5TH right, APPLY, MIRROR |
| CHORDS | CHORD ROOT, CHORD TYPE, CHORD SET, CHORD ADD, DEGREE, SEVENTH, DIATONIC, CHORD ON NOTE, PLAY STYLE, ARP STEP, DIRECTION, CHAINED SCALES |
| CLOCK | TEMPO, GATE, VELOCITY, HUMAN, OCTAVE, CHANNEL, RUN, DIRECTION, LENGTH, TURN 1 to 4 rates, SYNC |
| REC / MIDI | REC, REC PLAY, MIDI THRU, REC LENGTH, QUANTIZE, TOUCH, RANDOMIZE, RANDOM AMOUNT, PADS / KEYS |
| PRESETS | PRESET (scroll), LOAD, SAVE, DELETE, previous, next, page up, page down |

## 10. Recipes
- **A scale run**: HEX page, KEY = D, MODE = DORIAN, SPAN = TURN 3, APPLY, RUN.
- **2 against 3**: light a few notes on turn 2 and a few on turn 3; CLOCK page, TURN 2 = x2, TURN 3 = x3.
- **A chord arpeggio you play from the pads**: CHORDS page, CHORD ROOT = C, CHORD TYPE = M7, CHORD SET, PLAY STYLE = ARP UP-DOWN, ARP STEP = 1/16.
  Leave RUN off and hold a pad: C3 plays it in C, other pads transpose it.
- **A chord progression by hand**: CHORDS page, set DEGREE OF KEY and press DIATONIC for each chord, with PLAY STYLE = BLOCK.
- **Through all 12 keys**: light a major scale, CHAINED SCALES = SHARPS.
- **Record a line over the pattern**: REC, tap hexagons or play the pads, REC off. The loop plays with the pattern; CLEAR REC removes it.
- **Happy accidents**: REC / MIDI page, RANDOM AMOUNT = 25 %, press RANDOMIZE until you like it; UNDO steps back.

## 11. Troubleshooting
- **No sound**: STROBE has none. Check section 2: the "STROBE / MIDI Out" port must have Track enabled and be the input of an instrument track with monitoring on.
- **Nothing plays**: RUN must be on, or the Force playing with SYNC ON, or a key held with PADS / KEYS on. In HANDS style a turn whose rate is OFF is silent.
- **Taps do not light hexagons**: the touch mode is PLAY; switch to ENTER.
- **Pads sound twice**: MIDI THRU is on together with KEYS PLAY; turn THRU off.
- **The pattern is in the wrong key after using the pads**: the last key transposes while the clock keeps running; it resets when the clock stops.
- **STROBE does not follow the Force's tempo**: SYNC is OFF (CLOCK page).

## 12. What is not verified
STROBE runs on the author's Akai Force on MPC OS 3.9.1, but the 0.6.0 zip has not been signed off yet. In particular: the stop when only STROBE's RUN is going and the Force's transport is already stopped
depends on the Force sending an "all notes off" message, which is not confirmed; the data wheel on the preset list is not confirmed;
the aarch64 (Gen2) build has never run on a Gen2 device.
