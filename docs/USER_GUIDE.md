# STROBE user guide (0.6.0)

## Hearing it
STROBE makes no sound. It sends notes on its own MIDI port, **STROBE / MIDI Out**.
1. Load STROBE on a plugin track.
2. MPC Preferences > MIDI: enable **Track** on "STROBE / MIDI Out".
3. On the track with your instrument, choose that port as MIDI input and turn monitoring on.

## HEX page
- The spiral has 7 turns of 12 notes. Each note has its own colour; a lit hexagon is a note that plays.
- **ENTER / PLAY**: in ENTER a tap lights or unlights a hexagon; in PLAY a tap plays the note and leaves the pattern alone.
- **ZOOM**: press it, pick one of the six parts (two notes each), and that part is shown large with note names and turn numbers. ZOOM OUT goes back.
- **KEY, MODE, SPAN, APPLY**: lights that scale on the chosen turns.
- **MIRROR**: flips the pattern across the D / G# line and stays on until pressed again. A whole major scale lands on another scale's notes
  (G major becomes F major, C major lands on itself), so the readout changes to the mirrored name (C MAJOR becomes E PHRYGIAN).
- **5TH**: moves the key a fifth down or up and lights it. **SHIFT**: moves every lit note one step along the spiral. **UNDO**: one step back.
- The 12 lamps show which notes are sounding.

## CHORDS page
- **CHORD ROOT + CHORD TYPE**, then CHORD SET (replace) or CHORD ADD, on the turns in ON TURNS.
- **DEGREE OF KEY**, TRIAD / SEVENTH, then DIATONIC: the chord the key gives on that degree.
- **CHORD ON NOTE**: every note played also sounds that chord.
- **PLAY STYLE**: HANDS (one hand per turn sweeps round), ARP UP, ARP DOWN, ARP UP-DOWN, BLOCK (all lit notes together). ARP STEP sets the rate.
- **DIRECTION**: FWD, REV, BOOMERANG. **CHAINED SCALES**: each loop moves the figure on by a fifth, or its mirror by a fourth.
- ERASE TURNS, MIRROR, UNDO, REDO, CLEAR ALL.

## CLOCK page
- TEMPO, GATE, VELOCITY, HUMAN, OCTAVE, CHANNEL knobs; RUN; DIRECTION; LENGTH of one sweep; SHIFT.
- **TURN RATES**: each turn's hand can run at x1, x2, x3, x4, /2, /3, x1.5 or OFF. Different rates on different turns give polyrhythm.
- **SYNC ON**: follows the Force's tempo and position. **SYNC OFF**: own TEMPO and clock; the Force's play does not start it.
- When the Force's transport stops, RUN switches off.

## REC / MIDI page
- **REC**: starts the clock if needed and switches touch to PLAY. Tap hexagons or play notes into the track. Switch REC off and REC PLAY turns on.
- REC LENGTH (1 to 8 bars), QUANTIZE, CLEAR REC, MIDI THRU.
- **RANDOMIZE** with **RANDOM AMOUNT** (10% to 100%): new key, mode and chord, and the pattern rebuilt from them; never the same as before. UNDO goes back.
- **PADS / KEYS**: KEYS PLAY (a held key plays the pattern, also with RUN off, and transposes it; C3 = as lit), KEYS GATE (sounds only while a key is held), OFF.

## PRESETS page
- 312 factory presets, then your USER slots, then an EMPTY row. Tap a row, or use the arrows, PAGE buttons and Q-Link 1.
- LOAD applies it. SAVE overwrites a user slot, or makes a new one from the empty row or a factory preset. DELETE USER SLOT removes one.
- Your slots are kept in the plugin's `user` folder and survive updates.
