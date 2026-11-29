/* STROBE engine: a hex-spiral MIDI sequencer for Force / MPC OS (mpc-vst-plugins wrapper), by L'Cronx.
 * MIDI only: render() writes silence. Notes leave on an ALSA sequencer port ("STROBE" / "MIDI Out"), because MPC OS ignores a
 * plugin's VST MIDI output (docs/MIDI_TIMING.md in the wrapper repo). libasound is opened at run time (dlopen). The ALSA output,
 * the event queue and the song-position timing are VARIANT 0.1.2's (tested on a Force).
 *
 * The model: 84 hexagons on a spiral, 12 per turn, 7 turns. Hexagon n = turn n/12, pitch class n%12 at the angle (n%12)*30
 * degrees clockwise from the top; its MIDI note is OCTAVE*12 + n. A lit hexagon is a note of the sequence. One "hand" per turn
 * sweeps round the centre once every LENGTH beats (times that turn's RATE: polyrhythm) and plays the lit hexagons it passes.
 * Everything is derived from the song position, so the engine keeps no per-note state.
 * Touch = ENTER (a tap lights/unlights a hexagon) or PLAY (a tap plays the note and leaves the pattern alone; RECORD stores it).
 * RECORD also stores notes that arrive on the track's MIDI input. REC PLAY plays the recorded loop with the pattern. */
#include <alsa/asoundlib.h>
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <sys/stat.h>
#include <unistd.h>
#include "engine.h"
#include "params_gen.h"
#include "presets_gen.h"

#define NEVT 1024
#define NREC 512

typedef struct { double t; int ch, note, vel, lamp; } evt_t;      /* vel 0 = note off; lamp = pitch class to light or -1 */
typedef struct { double pos, len; int note, vel; long born; } rec_t;

typedef struct {
    float v[NPAR];
    unsigned char dirty[NPAR];
    int scan;
    int rev;
    /* ALSA */
    void *lib; snd_seq_t *seq; int port;
    int (*f_open)(snd_seq_t **, const char *, int, int);
    int (*f_name)(snd_seq_t *, const char *);
    int (*f_port)(snd_seq_t *, const char *, unsigned, unsigned);
    int (*f_out)(snd_seq_t *, snd_seq_event_t *);
    int (*f_close)(snd_seq_t *);
    /* timing */
    double last_end, ppq_int, bpm, idle_t, cur;
    int have_end, was_active;
    unsigned rng;
    evt_t ev[NEVT]; int nev;
    int lampc[12];
    int now[4], nnow;                 /* the last notes that sounded (for the NOW readout) */
    rec_t rec[NREC]; int nrec;
    int rec_open[128];                /* MIDI-in note awaiting its note-off: index into rec + 1 */
    double rec_t0[128];
    int thru_on[128];
    unsigned char un[64][NHEX], re[64][NHEX]; int nun, nre;   /* undo / redo: the lit hexagons before each change */
    int host_was;                     /* the Force transport was playing in the last block */
    int held, ktr; unsigned char kheld[128];   /* PADS / KEYS: keys held, and the transposition from the last one (C3 = 60 = as lit) */
    int gen, touch_before;            /* what lit the pattern last: 0 by hand, 1 figure, 2 chord, 3 diatonic chord */
    float (*usr)[NSAVE]; int nusr;    /* user preset slots (saved to <plugin folder>/user/presets.bin) */
    char path[600];
} V;

static float rnd(V *x) { x->rng ^= x->rng << 13; x->rng ^= x->rng >> 17; x->rng ^= x->rng << 5; return (x->rng & 0xFFFFFF) / 16777216.0f; }
static int idx_of(const char *k) { for (int i = 0; i < NPAR; i++) if (!strcmp(VPD[i].key, k)) return i; return -1; }
static void mark(V *x, int i) { x->dirty[i] = 1; }
static void setv(V *x, int i, float val) {
    if (val < VPD[i].min) val = VPD[i].min;
    if (val > VPD[i].max) val = VPD[i].max;
    if (x->v[i] != val) { x->v[i] = val; mark(x, i); x->rev++; }
}
static int iv(V *x, int p) { return (int)(x->v[p] + 0.5f); }
static int chan(V *x) { return iv(x, P_ch) - 1; }
static int note_of(V *x, int n) { int p = iv(x, P_oct) * 12 + n; return p < 0 ? 0 : p > 127 ? 127 : p; }
static double bpm_now(V *x) { return x->was_active && x->bpm > 0 ? x->bpm : x->v[P_tempo]; }

/* ---- MIDI output ---- */
static void alsa_open(V *x) {
    x->lib = dlopen("libasound.so.2", RTLD_NOW);
    if (!x->lib) return;
    x->f_open = dlsym(x->lib, "snd_seq_open");
    x->f_name = dlsym(x->lib, "snd_seq_set_client_name");
    x->f_port = dlsym(x->lib, "snd_seq_create_simple_port");
    x->f_out = dlsym(x->lib, "snd_seq_event_output_direct");
    x->f_close = dlsym(x->lib, "snd_seq_close");
    if (!x->f_open || !x->f_name || !x->f_port || !x->f_out) return;
    if (x->f_open(&x->seq, "default", SND_SEQ_OPEN_OUTPUT, 0) < 0) { x->seq = NULL; return; }
    x->f_name(x->seq, "STROBE");
    x->port = x->f_port(x->seq, "MIDI Out", SND_SEQ_PORT_CAP_READ | SND_SEQ_PORT_CAP_SUBS_READ,
                        SND_SEQ_PORT_TYPE_MIDI_GENERIC | SND_SEQ_PORT_TYPE_APPLICATION);
}
static void send_midi(V *x, int ch, int note, int vel) {
    if (!x->seq || x->port < 0) return;
    snd_seq_event_t e;
    snd_seq_ev_clear(&e);
    snd_seq_ev_set_source(&e, x->port);
    snd_seq_ev_set_subs(&e);
    snd_seq_ev_set_direct(&e);
    if (vel > 0) snd_seq_ev_set_noteon(&e, ch & 15, note & 127, vel);
    else snd_seq_ev_set_noteoff(&e, ch & 15, note & 127, 0);
    x->f_out(x->seq, &e);
}
/* the lamps are display only: set directly and picked up by the wrapper's display_rev poll (no per-note UpdateDisplay), like VARIANT's playhead */
static void lamp_show(V *x, int pc) {
    float nv = x->lampc[pc] > 0 ? 1.f : 0.f;
    if (x->v[P_lamp_0 + pc] != nv) { x->v[P_lamp_0 + pc] = nv; x->rev++; }
}
static void lamp_set(V *x, int pc, int on) {
    if (pc < 0 || pc > 11) return;
    x->lampc[pc] += on ? 1 : -1;
    if (x->lampc[pc] < 0) x->lampc[pc] = 0;
    lamp_show(x, pc);
}
static void push(V *x, double t, int ch, int note, int vel, int lamp) {
    if (x->nev >= NEVT) return;
    x->ev[x->nev++] = (evt_t){ t, ch, note, vel, lamp };
}
static void sent(V *x, evt_t *e) {
    send_midi(x, e->ch, e->note, e->vel);
    if (e->vel > 0) {
        if (x->nnow == 4) { memmove(x->now, x->now + 1, 3 * sizeof(int)); x->nnow = 3; }
        x->now[x->nnow++] = e->note; x->rev++;
    }
    if (e->lamp >= 0) lamp_set(x, e->lamp, e->vel > 0);
}
static void flush_due(V *x, double upto, int all) {
    /* offs first, then ons, each in time order */
    for (int pass = 0; pass < 2; pass++) {
        for (;;) {
            int best = -1;
            for (int i = 0; i < x->nev; i++) {
                int isoff = x->ev[i].vel == 0;
                if ((pass == 0) != isoff) continue;
                if (!all && x->ev[i].t >= upto) continue;
                if (best < 0 || x->ev[i].t < x->ev[best].t) best = i;
            }
            if (best < 0) break;
            sent(x, &x->ev[best]);
            x->ev[best] = x->ev[--x->nev];
        }
    }
}
static void silence(V *x) {
    /* send every pending note-off, drop pending note-ons */
    int n = 0;
    for (int i = 0; i < x->nev; i++) if (x->ev[i].vel == 0) x->ev[n++] = x->ev[i];
    x->nev = n;
    flush_due(x, 0, 1);
    for (int p = 0; p < 12; p++) { x->lampc[p] = 0; lamp_show(x, p); }
}

/* ---- the hand: lit hexagons -> notes ---- */
static double len_beats(V *x) { int li = iv(x, P_len); if (li < 0 || li > 7) li = 3; return LEN_BEATS[li]; }
/* CHAINED SCALES: every LENGTH the figure moves on by a fifth (SHARPS), or its mirror moves on by a fourth (FLATS MIRROR),
 * or twelve sharps then twelve of the mirror. Nothing in the pattern changes: the notes are moved as they are played. */
static int chain_mode(V *x, double t) {          /* 0 = as lit, 1 = sharps, 2 = mirror in flats */
    int c = iv(x, P_chain);
    if (c <= 0 || c > 3) return 0;
    if (c < 3) return c;
    long it = (long)floor(t / len_beats(x)); it = ((it % 24) + 24) % 24;
    return it < 12 ? 1 : 2;
}
static int chain_hex(V *x, int n, double t) {    /* the mirror: pitch class p -> (4 - p) mod 12 in the same turn */
    if (chain_mode(x, t) != 2) return n;
    return (n / 12) * 12 + ((4 - n % 12) % 12 + 12) % 12;
}
static int chain_tr(V *x, double t) {
    int m = chain_mode(x, t);
    if (!m) return 0;
    long it = (long)floor(t / len_beats(x)); it = ((it % 12) + 12) % 12;
    int tr = (int)((it * (m == 1 ? 7 : 5)) % 12);
    return tr > 6 ? tr - 12 : tr;
}
/* one note, plus its chord when CHORD ON NOTE is set (the note is the root) */
static void emit(V *x, double t, double len, int ch, int note, int vel) {
    int ct = iv(x, P_cnote), nn = 1;
    if (ct < 1 || ct > NCT) ct = 0; else nn = CT_N[ct - 1];
    for (int j = 0; j < nn; j++) {
        int q = note + (ct ? CT_IV[ct - 1][j] : 0);
        if (q > 127) continue;
        push(x, t, ch, q, vel, q % 12);
        push(x, t + len, ch, q, 0, q % 12);
    }
}
static void fire(V *x, int n, double t, double slot) {
    float hum = x->v[P_human] / 100.f;
    int vel = (int)(x->v[P_vel] + (rnd(x) - 0.5f) * 2.f * hum * 30.f + 0.5f);
    if (vel < 1) vel = 1;
    if (vel > 127) vel = 127;
    double gl = slot * (x->v[P_gate] / 100.0);
    if (gl < 0.01) gl = 0.01;
    int ch = chan(x);
    n = chain_hex(x, n, t);
    int tr = chain_tr(x, t);
    int note = note_of(x, n) + tr + (iv(x, P_keys) ? x->ktr : 0);
    while (note < 0) note += 12;
    while (note > 127) note -= 12;
    emit(x, t, gl, ch, note, vel);
}
static void hand_events(V *x, double t0, double t1) {
    int dir = iv(x, P_dir);
    double L = len_beats(x);
    for (int k = 0; k < NTURN; k++) {
        int ri = iv(x, P_rate1 + k); if (ri < 0 || ri > 7) ri = 0;
        double rm = RATE_MUL[ri];
        if (rm <= 0) continue;
        double D = L / rm;
        long i0 = (long)floor(t0 / D) - 1, i1 = (long)floor(t1 / D) + 1;
        for (int p = 0; p < 12; p++) {
            int n = k * 12 + p;
            if (!(int)x->v[P_hx_0 + n]) continue;
            for (long i = i0; i <= i1; i++) {
                int rev = dir == 1 || (dir == 2 && (i & 1));       /* BOOMERANG: every other sweep runs back */
                double ph = rev ? ((12 - p) % 12) / 12.0 : p / 12.0;
                double T = ((double)i + ph) * D;
                if (T >= t0 && T < t1) fire(x, n, T, D / 12.0);
            }
        }
    }
}
/* ARP / BLOCK: the lit hexagons, low to high, one per ARP STEP (or all together) */
static void arp_events(V *x, double t0, double t1) {
    int lit[NHEX], n = 0, st = iv(x, P_style);
    for (int h = 0; h < NHEX; h++) if ((int)x->v[P_hx_0 + h]) lit[n++] = h;
    if (!n) return;
    int ai = iv(x, P_astep); if (ai < 0 || ai > 4) ai = 1;
    double S = ASTEP_BEATS[ai];
    for (long k = (long)floor(t0 / S) - 1; k <= (long)floor(t1 / S) + 1; k++) {
        double T = (double)k * S;
        if (T < t0 || T >= t1) continue;
        if (st == 4) { for (int j = 0; j < n; j++) fire(x, lit[j], T, S); continue; }
        int idx;
        if (st == 3 && n > 1) { long P = 2 * n - 2, j = ((k % P) + P) % P; idx = (int)(j < n ? j : P - j); }
        else { idx = (int)(((k % n) + n) % n); if (st == 2) idx = n - 1 - idx; }
        fire(x, lit[idx], T, S);
    }
}
static void rec_events(V *x, double t0, double t1) {
    if (!(int)x->v[P_recplay] || !x->nrec) return;
    int ri = iv(x, P_reclen); if (ri < 0 || ri > 3) ri = 1;
    double LEN = RECLEN_BEATS[ri];
    for (int e = 0; e < x->nrec; e++) {
        rec_t *r = &x->rec[e];
        if (r->pos >= LEN) continue;
        long i0 = (long)floor((t0 - r->pos) / LEN) - 1;
        for (long i = i0; i <= i0 + 3; i++) {
            if (i <= r->born) continue;                       /* not in the pass it was played in */
            double T = (double)i * LEN + r->pos;
            if (T < t0 || T >= t1) continue;
            push(x, T, chan(x), r->note, r->vel, r->note % 12);
            push(x, T + r->len, chan(x), r->note, 0, r->note % 12);
        }
    }
}

/* ---- recording and live notes ---- */
static int rec_active(V *x) { return (int)x->v[P_rec] && x->was_active; }
static int rec_add(V *x, int note, int vel, double len, double *pos_out) {
    if (x->nrec >= NREC) return -1;
    int ri = iv(x, P_reclen); if (ri < 0 || ri > 3) ri = 1;
    double LEN = RECLEN_BEATS[ri];
    double pos = fmod(x->cur, LEN);
    long born = (long)floor(x->cur / LEN);
    int qi = iv(x, P_recq); if (qi < 0 || qi > 3) qi = 0;
    if (qi) { double q = RECQ_BEATS[qi]; pos = floor(pos / q + 0.5) * q; if (pos >= LEN) pos -= LEN; }
    if (pos_out) *pos_out = pos;
    x->rec[x->nrec] = (rec_t){ pos, len, note, vel, born };
    x->rev++;
    return x->nrec++;
}
static void live_note(V *x, int n) {
    double slot = (60.0 / bpm_now(x)) * 0.25;       /* a sixteenth, in seconds: only for the gate scale below */
    (void)slot;
    double len = x->v[P_gate] / 100.0 * 0.5;        /* beats */
    if (len < 0.05) len = 0.05;
    int note = note_of(x, n), vel = iv(x, P_vel);
    emit(x, x->cur, len, chan(x), note, vel);
    if (rec_active(x)) rec_add(x, note, vel, len, NULL);
}

/* ---- undo / redo of the lit hexagons ---- */
static void grab(V *x, unsigned char *d) { for (int n = 0; n < NHEX; n++) d[n] = (unsigned char)((int)x->v[P_hx_0 + n] != 0); }
static void put_back(V *x, const unsigned char *d) { for (int n = 0; n < NHEX; n++) setv(x, P_hx_0 + n, d[n] ? 1.f : 0.f); }
static void stack_push(unsigned char st[64][NHEX], int *cnt, V *x) {
    if (*cnt == 64) { memmove(st[0], st[1], 63 * NHEX); *cnt = 63; }
    grab(x, st[(*cnt)++]);
}
static void snap(V *x) { stack_push(x->un, &x->nun, x); x->nre = 0; }      /* call before every change to the pattern */
static void undo(V *x) { if (!x->nun) return; stack_push(x->re, &x->nre, x); put_back(x, x->un[--x->nun]); }
static void redo(V *x) { if (!x->nre) return; stack_push(x->un, &x->nun, x); put_back(x, x->re[--x->nre]); }
/* ---- pattern actions ---- */
static void clear_all(V *x) { for (int n = 0; n < NHEX; n++) setv(x, P_hx_0 + n, 0.f); }
static void apply_figure(V *x) {
    int si = iv(x, P_span), mi = iv(x, P_mode), key = iv(x, P_key);
    if (si < 0 || si > 9) si = 2;
    if (mi < 0 || mi >= (int)(sizeof MODE_N / sizeof MODE_N[0])) mi = 0;
    clear_all(x);
    for (int k = SPAN_LO[si]; k <= SPAN_HI[si]; k++)
        for (int p = 0; p < 12; p++) {
            int deg = ((p - key) % 12 + 12) % 12, in = 0;
            for (int j = 0; j < MODE_N[mi]; j++) if (MODE_IV[mi][j] == deg) in = 1;
            if (in) setv(x, P_hx_0 + k * 12 + p, 1.f);
        }
}
static int span_i(V *x) { int si = iv(x, P_span); return (si < 0 || si > 9) ? 2 : si; }
static void chord_light(V *x, int replace) {      /* CHORD ROOT + CHORD TYPE on the turns of SPAN */
    int si = span_i(x), ct = iv(x, P_ctype), root = iv(x, P_croot);
    if (ct < 0 || ct >= NCT) ct = 0;
    if (replace) clear_all(x);
    for (int k = SPAN_LO[si]; k <= SPAN_HI[si]; k++)
        for (int j = 0; j < CT_N[ct]; j++) setv(x, P_hx_0 + k * 12 + (root + CT_IV[ct][j]) % 12, 1.f);
}
static void chord_diatonic(V *x) {                /* thirds stacked on a degree of KEY / MODE (a seventh too with SEVENTH) */
    int si = span_i(x), mi = iv(x, P_mode), key = iv(x, P_key), d = iv(x, P_cdeg);
    if (mi < 0 || mi >= (int)(sizeof MODE_N / sizeof MODE_N[0])) mi = 0;
    int ns = MODE_N[mi], tones = (int)x->v[P_c7] ? 4 : 3;
    clear_all(x);
    for (int k = SPAN_LO[si]; k <= SPAN_HI[si]; k++)
        for (int j = 0; j < tones; j++) setv(x, P_hx_0 + k * 12 + (key + MODE_IV[mi][(d + 2 * j) % ns]) % 12, 1.f);
}
static void erase_span(V *x) {
    int si = span_i(x);
    for (int k = SPAN_LO[si]; k <= SPAN_HI[si]; k++) for (int p = 0; p < 12; p++) setv(x, P_hx_0 + k * 12 + p, 0.f);
}
static void mirror_pattern(V *x) {            /* across the D / Ab axis: pitch class p -> (4 - p) mod 12, same turn */
    float a[NHEX];
    for (int n = 0; n < NHEX; n++) a[n] = x->v[P_hx_0 + n];
    for (int k = 0; k < NTURN; k++)
        for (int p = 0; p < 12; p++) setv(x, P_hx_0 + k * 12 + ((4 - p) % 12 + 12) % 12, a[k * 12 + p]);
}
static void shift_pattern(V *x, int dir) {    /* every lit hexagon one step along the spiral */
    float a[NHEX];
    for (int n = 0; n < NHEX; n++) a[n] = x->v[P_hx_0 + n];
    for (int n = 0; n < NHEX; n++) { int s = n - dir; setv(x, P_hx_0 + n, (s >= 0 && s < NHEX) ? a[s] : 0.f); }
}

/* MIRROR also flips the recorded loop and, when the mirrored figure is a mode in the list, the KEY / MODE names (C MAJOR <-> E PHRYGIAN) */
static void mirror_all(V *x) {
    mirror_pattern(x);
    for (int e = 0; e < x->nrec; e++) { int pc = x->rec[e].note % 12, q = x->rec[e].note - pc + ((4 - pc) % 12 + 12) % 12; if (q <= 127) x->rec[e].note = q; }
    int mi = iv(x, P_mode), key = iv(x, P_key), nm = (int)(sizeof MODE_N / sizeof MODE_N[0]);
    if (mi < 0 || mi >= nm) return;
    unsigned inv = 0;
    for (int j = 0; j < MODE_N[mi]; j++) inv |= 1u << ((12 - MODE_IV[mi][j]) % 12);
    for (int m = 0; m < nm; m++) {
        unsigned s = 0;
        for (int j = 0; j < MODE_N[m]; j++) s |= 1u << MODE_IV[m][j];
        if (s == inv) { setv(x, P_key, (float)(((4 - key) % 12 + 12) % 12)); setv(x, P_mode, (float)m); return; }
    }
}
/* ---- RANDOMIZE: a new root / key (and mode, by the amount), a new chord, and the pattern rebuilt from them. Never the same as before. ---- */
static int rnd_n(V *x, int n) { int r = (int)(rnd(x) * (float)n); return r >= n ? n - 1 : r; }
static void randomize(V *x) {
    static const int MAXK[5] = { 1, 2, 3, 5, 6 };                       /* how far round the circle of fifths the key may go */
    static const float PM[5] = { 0.f, .25f, .5f, .75f, 1.f }, MUT[5] = { 0.f, .15f, .3f, .5f, .8f };
    int a = iv(x, P_rndamt); if (a < 0) a = 0; if (a > 4) a = 4;
    int nm = (int)(sizeof MODE_N / sizeof MODE_N[0]);
    int key0 = iv(x, P_key), mode0 = iv(x, P_mode), croot0 = iv(x, P_croot), ctype0 = iv(x, P_ctype), cdeg0 = iv(x, P_cdeg), cnote0 = iv(x, P_cnote);
    if (mode0 < 0 || mode0 >= nm) mode0 = 0;
    unsigned char before[NHEX], now[NHEX];
    grab(x, before);
    int gen = x->gen, any = 0;
    for (int n = 0; n < NHEX; n++) any |= before[n];
    if (!any && gen == 0) gen = 1;
    for (int tries = 0; tries < 24; tries++) {
        put_back(x, before);
        int d = (7 * (1 + rnd_n(x, MAXK[a]))) % 12;
        if (rnd(x) < .5f) d = (12 - d) % 12;
        int key = (key0 + d) % 12, mode = mode0;
        if (rnd(x) < PM[a]) { int lim = (a <= 2 && mode0 < 7) ? 7 : nm; do mode = rnd_n(x, lim); while (mode == mode0); }
        setv(x, P_key, (float)key); setv(x, P_mode, (float)mode);
        int ns = MODE_N[mode], di = 0, croot = croot0;
        for (int g = 0; g < 16 && croot == croot0; g++) { di = rnd_n(x, ns); croot = (key + MODE_IV[mode][di]) % 12; }
        if (croot == croot0) croot = (croot0 + 7) % 12;
        int ctype = ctype0;
        if (a >= 2) { do ctype = rnd_n(x, NCT); while (ctype == ctype0); }
        else if (ns == 7) {                                              /* small amounts: the chord the key gives on that note */
            int th = (MODE_IV[mode][(di + 2) % 7] - MODE_IV[mode][di] + 12) % 12, fi = (MODE_IV[mode][(di + 4) % 7] - MODE_IV[mode][di] + 12) % 12;
            if (th == 4 && fi == 7) ctype = 0; else if (th == 3 && fi == 7) ctype = 1; else if (th == 3 && fi == 6) ctype = 5; else if (th == 4 && fi == 8) ctype = 6;
        }
        setv(x, P_croot, (float)croot); setv(x, P_ctype, (float)ctype);
        if (cnote0 > 0 && a >= 2) { int c; do c = 1 + rnd_n(x, NCT); while (c == cnote0); setv(x, P_cnote, (float)c); }
        if (gen == 1) apply_figure(x);
        else if (gen == 2) chord_light(x, 1);
        else if (gen == 3) { int dg; do dg = rnd_n(x, 7); while (dg == cdeg0); setv(x, P_cdeg, (float)dg); chord_diatonic(x); }
        else {                                                           /* a pattern entered by hand: moved to the new key, some notes moved to other notes of it */
            memset(now, 0, sizeof now);
            for (int k = 0; k < NTURN; k++) for (int p = 0; p < 12; p++) if (before[k * 12 + p]) now[k * 12 + (p + d) % 12] = 1;
            for (int n = 0; n < NHEX; n++) {
                if (!now[n] || rnd(x) >= MUT[a]) continue;
                for (int g = 0; g < 8; g++) {
                    int q = (n / 12) * 12 + (key + MODE_IV[mode][rnd_n(x, ns)]) % 12;
                    if (!now[q]) { now[n] = 0; now[q] = 2; break; }       /* 2: placed in this pass, not moved again */
                }
            }
            put_back(x, now);
        }
        grab(x, now);
        if (memcmp(now, before, NHEX)) break;
    }
}
/* ---- PRESETS page: factory presets, then the user's slots, then one empty slot to save into ---- */
#define USER_MAX 9700
static int ptotal(V *x) { return NFAC + x->nusr + 1; }
static void pl_clamp(V *x) {
    int c = iv(x, P_pl_cur), t = ptotal(x);
    if (c > t - 1) c = t - 1;
    if (c < 0) c = 0;
    setv(x, P_pl_cur, (float)c);
}
static void pl_name(V *x, int e, char *b, int n) {
    if (e < NFAC) snprintf(b, (size_t)n, "%03d %s", e + 1, FNAME[e]);
    else if (e < NFAC + x->nusr) snprintf(b, (size_t)n, "%03d USER %03d", e + 1, e - NFAC + 1);
    else snprintf(b, (size_t)n, "%03d - EMPTY: SAVE HERE -", e + 1);
}
typedef struct { char path[600]; unsigned char *buf; size_t len; } wjob_t;
static pthread_mutex_t g_wlock = PTHREAD_MUTEX_INITIALIZER;
static void *write_job(void *a) {
    wjob_t *j = a; char tmp[640];
    snprintf(tmp, sizeof tmp, "%s.tmp", j->path);
    pthread_mutex_lock(&g_wlock);
    FILE *f = fopen(tmp, "wb");
    if (f) { size_t w = fwrite(j->buf, 1, j->len, f); fclose(f); if (w == j->len) rename(tmp, j->path); else remove(tmp); }
    pthread_mutex_unlock(&g_wlock);
    free(j->buf); free(j); return NULL;
}
static void pl_persist(V *x) {       /* the file is written on its own thread, never on the host's or the audio thread */
    if (!x->path[0]) return;
    size_t len = 16 + (size_t)x->nusr * NSAVE * sizeof(float);
    wjob_t *j = calloc(1, sizeof *j); if (!j) return;
    j->buf = malloc(len); if (!j->buf) { free(j); return; }
    int hd[4] = { 0x42525453, 1, x->nusr, NSAVE };           /* "STRB", version, slots, values per slot */
    memcpy(j->buf, hd, 16); if (x->nusr) memcpy(j->buf + 16, x->usr, len - 16);
    j->len = len; snprintf(j->path, sizeof j->path, "%s", x->path);
    pthread_t t; if (pthread_create(&t, NULL, write_job, j) == 0) pthread_detach(t); else { free(j->buf); free(j); }
}
static void pl_read(V *x) {
    FILE *f = fopen(x->path, "rb"); if (!f) return;
    int hd[4];
    if (fread(hd, 4, 4, f) == 4 && hd[0] == 0x42525453 && hd[1] == 1 && hd[3] == NSAVE && hd[2] >= 0 && hd[2] <= USER_MAX) {
        float (*u)[NSAVE] = hd[2] ? malloc((size_t)hd[2] * sizeof *u) : NULL;
        if (hd[2] == 0 || (u && fread(u, sizeof *u, (size_t)hd[2], f) == (size_t)hd[2])) { x->usr = u; x->nusr = hd[2]; u = NULL; }
        free(u);
    }
    fclose(f);
}
static void pl_load(V *x) {
    int e = iv(x, P_pl_cur); float tmp[NSAVE]; const float *src;
    if (e < NFAC) { for (int i = 0; i < NSAVE; i++) tmp[i] = (float)FVAL[e][i]; src = tmp; }
    else if (e < NFAC + x->nusr) src = x->usr[e - NFAC];
    else return;                                   /* the empty slot holds nothing */
    silence(x);
    setv(x, P_touch, 0.f);                         /* the hexagons are set, not played */
    for (int i = 0; i < NSAVE; i++) setv(x, SAVE_P[i], src[i]);
}
static void pl_save(V *x) {          /* a user slot is overwritten; a factory preset is never touched: it saves as a new slot */
    int e = iv(x, P_pl_cur), slot;
    if (e >= NFAC && e < NFAC + x->nusr) slot = e - NFAC;
    else {
        if (x->nusr >= USER_MAX) return;
        float (*n)[NSAVE] = realloc(x->usr, (size_t)(x->nusr + 1) * sizeof *n);
        if (!n) return;
        x->usr = n; slot = x->nusr++;
    }
    for (int i = 0; i < NSAVE; i++) x->usr[slot][i] = x->v[SAVE_P[i]];
    setv(x, P_pl_cur, (float)(NFAC + slot));
    pl_persist(x); x->rev++;
}
static void pl_delete(V *x) {
    int e = iv(x, P_pl_cur);
    if (e < NFAC || e >= NFAC + x->nusr) return;
    int s = e - NFAC;
    memmove(x->usr[s], x->usr[s + 1], (size_t)(x->nusr - s - 1) * sizeof *x->usr);
    x->nusr--; pl_clamp(x); pl_persist(x); x->rev++;
}
static void pl_move(V *x, int d) { setv(x, P_pl_cur, (float)(iv(x, P_pl_cur) + d)); pl_clamp(x); }
static void action(V *x, int k) {
    if (k >= P_zsel1 && k <= P_zsel6) { setv(x, P_view, (float)(k - P_zsel1 + 1)); setv(x, P_zoomsel, 0.f); return; }
    switch (k) {
    case P_zoomout: setv(x, P_view, 0.f); setv(x, P_zoomsel, 0.f); break;
    case P_apply: snap(x); apply_figure(x); x->gen = 1; break;
    case P_randomize: snap(x); randomize(x); break;
    case P_clear: snap(x); clear_all(x); x->gen = 0; break;
    case P_chain_l: snap(x); setv(x, P_key, (float)((iv(x, P_key) + 5) % 12)); apply_figure(x); x->gen = 1; break;
    case P_chain_r: snap(x); setv(x, P_key, (float)((iv(x, P_key) + 7) % 12)); apply_figure(x); x->gen = 1; break;
    case P_shift_l: snap(x); shift_pattern(x, -1); x->gen = 0; break;
    case P_shift_r: snap(x); shift_pattern(x, 1); x->gen = 0; break;
    case P_chord_set: snap(x); chord_light(x, 1); x->gen = 2; break;
    case P_chord_add: snap(x); chord_light(x, 0); x->gen = 2; break;
    case P_chord_dia: snap(x); chord_diatonic(x); x->gen = 3; break;
    case P_erase_span: snap(x); erase_span(x); break;
    case P_undo: undo(x); break;
    case P_redo: redo(x); break;
    case P_clearrec: x->nrec = 0; x->rev++; break;
    case P_pl_load: snap(x); pl_load(x); x->gen = 0; setv(x, P_mirror, 0.f); break;
    case P_pl_save: pl_save(x); break;
    case P_pl_del: pl_delete(x); break;
    case P_pl_prev: pl_move(x, -1); break;
    case P_pl_next: pl_move(x, 1); break;
    case P_pl_up: pl_move(x, -PL_ROWS); break;
    case P_pl_dn: pl_move(x, PL_ROWS); break;
    default: break;
    }
}

static void *create(const char *d) {
    V *x = calloc(1, sizeof *x);
    if (d && d[0] && strlen(d) < 560) { mkdir(d, 0755); snprintf(x->path, sizeof x->path, "%s/presets.bin", d); pl_read(x); }
    for (int i = 0; i < NPAR; i++) x->v[i] = VPD[i].def;
    x->rng = 0x2545F491u; x->port = -1;
    alsa_open(x);
    return x;
}
static void destroy(void *i) {
    V *x = i;
    silence(x);
    for (int n = 0; n < 128; n++) if (x->thru_on[n]) send_midi(x, x->thru_on[n] - 1, n, 0);
    if (x->seq && x->f_close) x->f_close(x->seq);
    if (x->lib) dlclose(x->lib);
    free(x->usr);
    free(x);
}
static void midi(void *i, const uint8_t *m, int n) {
    V *x = i;
    if (n < 3) return;
    int st = m[0] & 0xf0, note = m[1] & 127, on = st == 0x90 && m[2] > 0, off = st == 0x80 || (st == 0x90 && m[2] == 0);
    if (st == 0xB0 && (m[1] == 120 || m[1] == 123)) {       /* all sound off / all notes off (STOP ALL): everything stops */
        setv(x, P_run, 0.f); x->held = 0; memset(x->kheld, 0, sizeof x->kheld); silence(x);
        return;
    }
    if (!on && !off) return;
    int thru = (int)x->v[P_thru];
    if (on && iv(x, P_keys)) { if (!x->kheld[note]) { x->kheld[note] = 1; x->held++; } x->ktr = note - 60; }
    if (off && x->kheld[note]) { x->kheld[note] = 0; if (x->held > 0) x->held--; }
    if (on) {
        if (thru) { send_midi(x, chan(x), note, m[2]); x->thru_on[note] = chan(x) + 1; }
        if (rec_active(x)) {
            int r = rec_add(x, note, m[2], 0.25, NULL);
            if (r >= 0) { x->rec_open[note] = r + 1; x->rec_t0[note] = x->cur; }
        }
    } else {
        if (x->thru_on[note]) { send_midi(x, x->thru_on[note] - 1, note, 0); x->thru_on[note] = 0; }
        if (x->rec_open[note]) {
            int r = x->rec_open[note] - 1;
            if (r < x->nrec) { double l = x->cur - x->rec_t0[note]; x->rec[r].len = l < 0.05 ? 0.05 : l; }
            x->rec_open[note] = 0;
        }
    }
}
static void set_param(void *i, const char *k, const char *val) {
    V *x = i;
    if (!strncmp(k, "pl_", 3) && k[3] >= '1' && k[3] <= '0' + PL_ROWS && !k[4]) {     /* a tap on a list row selects it (the off echo is ignored) */
        if (atof(val) > 0.5) { int e = (iv(x, P_pl_cur) / PL_ROWS) * PL_ROWS + (k[3] - '1'); if (e < ptotal(x)) setv(x, P_pl_cur, (float)e); }
        return;
    }
    int p = idx_of(k);
    if (p < 0 || VPD[p].kind == 3) return;
    float f = (float)atof(val);
    if (VPD[p].kind == 2) { if (f >= 0.5f) { action(x, p); x->rev++; } return; }
    if (p >= P_hx_0 && p < P_hx_0 + NHEX) {
        if (iv(x, P_touch) == 1) {                 /* PLAY: the tap plays the note, the pattern stays as it was */
            if (f != x->v[p]) { live_note(x, p - P_hx_0); mark(x, p); x->rev++; }
            return;
        }
        if ((f >= 0.5f) != ((int)x->v[p] != 0)) { snap(x); x->gen = 0; }
        setv(x, p, f);
        return;
    }
    if (f < VPD[p].min) f = VPD[p].min;
    if (f > VPD[p].max) f = VPD[p].max;
    if (p == P_zoomsel && f >= 0.5f && iv(x, P_view) != 0) { setv(x, P_view, 0.f); setv(x, P_zoomsel, 0.f); mark(x, p); return; }
    if (p >= P_lamp_0 && p < P_lamp_0 + 12) return;   /* lamps belong to the engine */
    int was = x->v[p] >= 0.5f, is = f >= 0.5f;
    x->v[p] = f;
    if (p == P_pl_cur) { pl_clamp(x); mark(x, p); }
    if (p == P_keys) { x->held = 0; memset(x->kheld, 0, sizeof x->kheld); if (f < 0.5f) x->ktr = 0; }
    if (p == P_mirror && was != is) { snap(x); mirror_all(x); x->gen = 0; }       /* latched: on = mirrored, off = back */
    if (p == P_rec && was != is) {
        if (is) {                              /* recording needs the clock and PLAY touch: both are switched on here */
            x->touch_before = iv(x, P_touch); setv(x, P_touch, 1.f);
            if (!x->was_active) setv(x, P_run, 1.f);
        } else {                               /* done: touch back as it was, and the loop plays */
            setv(x, P_touch, (float)x->touch_before);
            if (x->nrec) setv(x, P_recplay, 1.f);
        }
    }
    if (p == P_recplay && is && !was && !x->was_active) setv(x, P_run, 1.f);
    if (p == P_run && f < 0.5f) silence(x);
    if (p == P_rec && f >= 0.5f) { for (int n = 0; n < 128; n++) x->rec_open[n] = 0; }
    x->rev++;
}
static void note_text(int note, char *b, int n) {
    snprintf(b, (size_t)n, "%s%d", NOTE_NAME[note % 12], note / 12 - 1);
}
static int get_param(void *i, const char *k, char *b, int n) {
    V *x = i;
    if (!strcmp(k, "display_rev")) return snprintf(b, (size_t)n, "%d", x->rev);
    if (!strncmp(k, "pl_", 3) && k[3] >= '1' && k[3] <= '0' + PL_ROWS) {      /* list row text, and "<row>_on": the selected row */
        int e = (iv(x, P_pl_cur) / PL_ROWS) * PL_ROWS + (k[3] - '1');
        if (!strcmp(k + 4, "_on")) return snprintf(b, (size_t)n, "%d", e == iv(x, P_pl_cur));
        if (k[4]) return 0;
        if (e >= ptotal(x)) return snprintf(b, (size_t)n, "%s", "");
        pl_name(x, e, b, n); return (int)strlen(b);
    }
    if (!strcmp(k, "tx_plname")) { pl_name(x, iv(x, P_pl_cur), b, n); return (int)strlen(b); }
    if (!strcmp(k, "tx_plinfo")) return snprintf(b, (size_t)n, "%d FACTORY + %d USER%s", NFAC, x->nusr, x->path[0] ? "" : " (NOT SAVED)");
    if (!strcmp(k, "tx_chord")) {
        int ct = iv(x, P_ctype), r = iv(x, P_croot);
        if (ct < 0 || ct >= NCT) ct = 0;
        if (r < 0 || r > 11) r = 0;
        return snprintf(b, (size_t)n, "%s %s", NOTE_NAME[r], CT_NAME[ct]);
    }
    if (!strcmp(k, "tx_part")) {
        int vw = iv(x, P_view);
        if (vw < 1 || vw > 6) return snprintf(b, (size_t)n, "%s", (int)x->v[P_zoomsel] ? "PICK A PART" : "OVERVIEW");
        return snprintf(b, (size_t)n, "PART %d %s", vw, PART_PCS[vw - 1]);
    }
    if (!strcmp(k, "tx_key")) {
        int mi = iv(x, P_mode), ke = iv(x, P_key);
        if (mi < 0 || mi >= (int)(sizeof MODE_N / sizeof MODE_N[0])) mi = 0;
        if (ke < 0 || ke > 11) ke = 0;
        return snprintf(b, (size_t)n, "%s %s", NOTE_NAME[ke], MODE_NAME[mi]);
    }
    if (!strcmp(k, "tx_now")) {
        char t[4][8], o[64] = "";
        for (int q = 0; q < x->nnow; q++) { note_text(x->now[q], t[q], 8); strncat(o, t[q], sizeof o - strlen(o) - 2); strncat(o, " ", sizeof o - strlen(o) - 1); }
        return snprintf(b, (size_t)n, "%s", x->nnow ? o : "-");
    }
    if (!strcmp(k, "tx_rec")) {
        if ((int)x->v[P_rec]) return snprintf(b, (size_t)n, x->was_active ? "REC %d" : "REC WAIT", x->nrec);
        return snprintf(b, (size_t)n, "%d EVENTS", x->nrec);
    }
    if (!strcmp(k, "tx_bpm")) return snprintf(b, (size_t)n, "%d BPM", (int)(bpm_now(x) + 0.5));
    if (!strcmp(k, "tx_ch")) return snprintf(b, (size_t)n, "CH %d", iv(x, P_ch));
    int p = idx_of(k);
    if (p >= 0) return snprintf(b, (size_t)n, "%g", (double)x->v[p]);
    return 0;
}
int mpc_engine_changed(void *i, char *key, int len) {
    V *x = i;
    while (x->scan < NPAR) {
        int p = x->scan++;
        if (x->dirty[p]) { x->dirty[p] = 0; snprintf(key, (size_t)len, "%s", VPD[p].key); return 1; }
    }
    x->scan = 0;
    return 0;
}
static void render(void *i, int16_t *o, int f) { (void)i; memset(o, 0, (size_t)f * 4); }

static void song_pos(void *i, double ppq, double bpm, int playing, int frames) {
    V *x = i;
    int sync = iv(x, P_sync);
    if (x->host_was && !playing) {             /* the Force stopped (STOP / STOP ALL): the internal clock stops with it */
        setv(x, P_run, 0.f); x->held = 0; memset(x->kheld, 0, sizeof x->kheld);
    }
    x->host_was = playing;
    int host = sync && playing && ppq >= 0 && bpm > 0;       /* SYNC off: own clock and TEMPO, whatever the Force does */
    int run = (int)x->v[P_run];
    int km = iv(x, P_keys);
    int active = host || run || (km && x->held > 0);        /* a held key runs the clock too */
    double tempo = (sync && bpm > 0) ? bpm : x->v[P_tempo];   /* SYNC on: the Force tempo, also for RUN while the Force is stopped */
    double t0, t1;
    x->bpm = tempo;
    if (!active) {
        x->idle_t += frames * x->v[P_tempo] / 60.0 / 44100.0;   /* lets a played note end while stopped */
        x->cur = x->idle_t;
        flush_due(x, x->idle_t, 0);
        x->ktr = 0;
        if (x->was_active) { silence(x); x->was_active = 0; x->have_end = 0; x->rev++; }
        return;
    }
    if (host) t0 = ppq; else {
        if (!x->was_active || x->have_end == 0) x->ppq_int = 0;
        t0 = x->ppq_int;
    }
    t1 = t0 + frames * tempo / 60.0 / 44100.0;
    if (!x->was_active) { silence(x); x->was_active = 1; x->rev++; }
    else if (x->have_end && (t0 < x->last_end - 1.0 || t0 > x->last_end + 1.0)) silence(x);
    x->have_end = 1;
    if (km == 2 && x->held == 0) ;                           /* KEYS GATE: the pattern sounds only while a key is held */
    else if (iv(x, P_style) > 0) arp_events(x, t0, t1); else hand_events(x, t0, t1);
    rec_events(x, t0, t1);
    flush_due(x, t1, 0);
    x->last_end = t1;
    x->cur = t1;
    if (!host) x->ppq_int = t1;
}

static const mpc_engine_t ENGINE = { create, destroy, midi, set_param, get_param, render, NULL, song_pos };
const mpc_engine_t *mpc_engine(void) { return &ENGINE; }
