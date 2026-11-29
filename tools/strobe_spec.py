"""STROBE: the single source of truth (parameters in VST index order, append only; modes; rates; hex geometry).
Everything else (params.json, params_gen.h, layout.conf, presets.json, skin art) is generated from here."""
import math

NOTE_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
NHEX = 84            # 7 turns x 12 notes; hex n: turn n//12, pitch class n%12, MIDI note = OCT*12 + n
NTURN = 7
# modes: name, intervals (the "figure" lit on the spiral by APPLY)
MODES = [("MAJOR",[0,2,4,5,7,9,11]),("DORIAN",[0,2,3,5,7,9,10]),("PHRYGIAN",[0,1,3,5,7,8,10]),("LYDIAN",[0,2,4,6,7,9,11]),
         ("MIXOLYDIAN",[0,2,4,5,7,9,10]),("MINOR",[0,2,3,5,7,8,10]),("LOCRIAN",[0,1,3,5,6,8,10]),
         ("HARM MINOR",[0,2,3,5,7,8,11]),("MEL MINOR",[0,2,3,5,7,9,11]),("PENTA MAJ",[0,2,4,7,9]),("PENTA MIN",[0,3,5,7,10]),
         ("BLUES",[0,3,5,6,7,10]),("WHOLE TONE",[0,2,4,6,8,10]),("DIMINISHED",[0,2,3,5,6,8,9,11]),("CHROMATIC",list(range(12)))]
LENS = [("1 BEAT",1),("2 BEATS",2),("3 BEATS",3),("4 BEATS",4),("6 BEATS",6),("8 BEATS",8),("12 BEATS",12),("16 BEATS",16)]
RATES = [("x1",1.0),("x2",2.0),("x3",3.0),("x4",4.0),("/2",0.5),("/3",1/3),("x1.5",1.5),("OFF",0.0)]
SPANS = [("TURN 1",(0,0)),("TURN 2",(1,1)),("TURN 3",(2,2)),("TURN 4",(3,3)),("TURN 5",(4,4)),("TURN 6",(5,5)),("TURN 7",(6,6)),
         ("TURNS 2-3",(1,2)),("TURNS 3-5",(2,4)),("ALL TURNS",(0,6))]
RECLENS = [("1 BAR",4),("2 BARS",8),("4 BARS",16),("8 BARS",32)]
RECQS = [("OFF",0.0),("1/16",0.25),("1/8",0.5),("1/4",1.0)]
ONOFF = ["off","on"]
PARTS = ["OVERVIEW"]+["PART %d"%i for i in range(1,7)]
PART_NAMES = ["%s %s"%(NOTE_NAMES[2*j],NOTE_NAMES[2*j+1]) for j in range(6)]   # the two pitch classes in part j+1

P = []
def add(key,name,kind="val",mn=0,mx=1,df=0,opts=None,display=None,unit=None,**kw):
    d=dict(key=key,name=name,kind=kind,min=mn,max=mx,default=df,opts=opts,display=display,unit=unit); d.update(kw); P.append(d)
def knob(key,name,mn,mx,df,unit=None): add(key,name,"val",mn,mx,df,display="int",unit=unit)
def tog(key,name,df=0): add(key,name,"opt",opts=ONOFF,df=df)
def mom(key,name,**kw): add(key,name,"mom",momentary=True,**kw)
def txt(key,name): add(key,name,"str",display="string",poll=True)
# ---- HEX page ----
tog("run","RUN / STOP"); tog("rec","RECORD"); tog("recplay","REC PLAY")
add("touch","TOUCH","opt",opts=["ENTER","PLAY"],df=0)
tog("zoomsel","ZOOM"); mom("zoomout","ZOOM OUT")
add("key","KEY","opt",opts=NOTE_NAMES,df=0)
add("mode","MODE","opt",opts=[m[0] for m in MODES],df=0)
add("span","SPAN","opt",opts=[s[0] for s in SPANS],df=2)
mom("apply","APPLY FIGURE"); tog("mirror","MIRROR"); mom("clear","CLEAR ALL")
mom("chain_l","5TH LEFT"); mom("chain_r","5TH RIGHT"); mom("clearrec","CLEAR REC")
mom("shift_l","SHIFT LEFT"); mom("shift_r","SHIFT RIGHT")
add("view","VIEW","opt",opts=PARTS,df=0)
for j in range(1,7): mom("zsel%d"%j,"ZOOM PART %d"%j)
# ---- CLOCK page ----
knob("tempo","TEMPO",30,300,120); knob("gate","GATE",5,100,60,"%"); knob("vel","VELOCITY",1,127,100)
knob("human","HUMAN",0,100,0,"%"); knob("oct","OCTAVE",0,8,3); knob("ch","CHANNEL",1,16,1)
add("len","LENGTH","opt",opts=[l[0] for l in LENS],df=3)
add("dir","DIRECTION","opt",opts=["FWD","REV","BOOMERANG"],df=0)
for t in range(1,NTURN+1): add("rate%d"%t,"TURN %d RATE"%t,"opt",opts=[r[0] for r in RATES],df=0)
# ---- REC / MIDI page ----
add("reclen","REC LENGTH","opt",opts=[r[0] for r in RECLENS],df=1)
add("recq","REC QUANTIZE","opt",opts=[r[0] for r in RECQS],df=0)
tog("thru","MIDI THRU")
# ---- live text and lamps ----
for k,n in (("tx_part","PART TEXT"),("tx_key","KEY TEXT"),("tx_now","NOW TEXT"),("tx_rec","REC TEXT"),("tx_bpm","BPM TEXT"),("tx_ch","CH TEXT")): txt(k,n)
for p in range(12): add("lamp_%d"%p,"LAMP %s"%NOTE_NAMES[p],"opt",opts=ONOFF,df=0,poll=False)
# ---- the 84 hexagons (real parameters, so presets, automation and projects keep every note) ----
for n in range(NHEX): add("hx_%d"%n,"HEX %d %s T%d"%(n,NOTE_NAMES[n%12],n//12+1),"opt",opts=ONOFF,df=0)

# ---- PRESETS page (appended: keeps every earlier parameter index) ----
PL_ROWS = 8
add("pl_cur","PRESET","val",0,9999,0,display="int",nudge_pct=2)      # the selected entry: factory presets, then user slots, then the empty slot
for r in range(1,PL_ROWS+1): txt("pl_%d"%r,"PRESET ROW %d"%r)
mom("pl_load","LOAD PRESET"); mom("pl_save","SAVE PRESET"); mom("pl_del","DELETE USER SLOT")
mom("pl_prev","PRESET PREV"); mom("pl_next","PRESET NEXT"); mom("pl_up","PRESET PAGE UP"); mom("pl_dn","PRESET PAGE DOWN")
txt("tx_plname","PRESET NAME"); txt("tx_plinfo","PRESET INFO")
# what a preset holds (touch, channel, thru, rec settings and the REC loop are not part of a preset)
SAVE_KEYS = ["key","mode","span","tempo","gate","vel","human","oct","len","dir"]+["rate%d"%t for t in range(1,NTURN+1)]+["hx_%d"%n for n in range(NHEX)]

# ---- CHORDS / PLAY page (appended) ----
CTYPES = [("MAJOR",[0,4,7]),("MINOR",[0,3,7]),("7",[0,4,7,10]),("MAJ7",[0,4,7,11]),("M7",[0,3,7,10]),("DIM",[0,3,6]),("AUG",[0,4,8]),("DIM7",[0,3,6,9])]
DEGS = ["I","II","III","IV","V","VI","VII"]
STYLES = ["HANDS","ARP UP","ARP DOWN","ARP UP-DOWN","BLOCK"]
ASTEPS = [("1/16",0.25),("1/8",0.5),("1/4",1.0),("1/2",2.0),("1 BAR",4.0)]
CHAINS = ["OFF","SHARPS","FLATS MIRROR","SHARPS+MIRROR"]
add("croot","CHORD ROOT","opt",opts=NOTE_NAMES,df=0)
add("ctype","CHORD TYPE","opt",opts=[c[0] for c in CTYPES],df=0)
mom("chord_set","CHORD SET"); mom("chord_add","CHORD ADD")
add("cdeg","DEGREE","opt",opts=DEGS,df=0); tog("c7","SEVENTH"); mom("chord_dia","DIATONIC CHORD")
add("cnote","CHORD ON NOTE","opt",opts=["OFF"]+[c[0] for c in CTYPES],df=0)
add("style","PLAY STYLE","opt",opts=STYLES,df=0)
add("astep","ARP STEP","opt",opts=[a[0] for a in ASTEPS],df=1)
add("chain","CHAINED SCALES","opt",opts=CHAINS,df=0)
mom("undo","UNDO"); mom("redo","REDO"); mom("erase_span","ERASE SPAN")
txt("tx_chord","CHORD TEXT")
SAVE_KEYS += ["style","astep","chain","cnote"]
# ---- RANDOMIZE (appended) ----
RNDAMTS = ["10%","25%","50%","75%","100%"]
add("rndamt","RANDOM AMOUNT","opt",opts=RNDAMTS,df=2)
mom("randomize","RANDOMIZE")
# ---- pads / keys (appended) ----
add("keys","PADS / KEYS","opt",opts=["OFF","KEYS PLAY","KEYS GATE"],df=1)
# ---- clock sync (appended) ----
tog("sync","SYNC",df=1)
KEYS=[p["key"] for p in P]

# ---- hex geometry (page pixels, y before the 86 px plugin-area offset) ----
FIELD = (8, 8, 624, 612)            # x, y, w, h of the hex field box
CX, CY = FIELD[0]+FIELD[2]//2, FIELD[1]+FIELD[3]//2
R0, DR = 46.0, 2.2                  # radius of note 0, radius added per note (26.4 px per turn)
S_OV = 13                           # overview hexagon circumradius
OVK = 1.08                          # overview scale of the spiral
KZ = 2.9                            # zoom factor of a part view
def hex_polar(n):
    """angle (deg, clockwise from the top) and radius of hexagon n in the overview"""
    return (n % 12) * 30.0, R0 + n * DR
def ov_pos(n):
    a, r = hex_polar(n)
    return CX + OVK*r * math.sin(math.radians(a)), CY - OVK*r * math.cos(math.radians(a))
def part_of(n): return (n % 12) // 2          # 0..5
def part_pos(n):
    """centre of hexagon n in its part view (the wedge, turned so its middle points up, scaled by KZ)"""
    j = part_of(n); a, r = hex_polar(n)
    d = math.radians(a - (60.0*j + 15.0))
    u, v = r*math.sin(d), r*math.cos(d)
    return CX + u*KZ, CY - (v - 132.0)*KZ
