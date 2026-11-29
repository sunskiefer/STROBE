#!/usr/bin/env python3
"""Generate the STROBE skin art + layout.conf (run: python3 tools/gen_skin.py). Needs Pillow, numpy, scipy, Inter fonts.
Tiles, readouts, knobs and the page header are VARIANT's look (same text, shape, light). The hexagon field (hexagons, lines, lit/unlit
colours) uses the PALETTE below: ONE place to change the geometry colours. Writes skin/art/*.png, skin/layout.conf, skin/layout_map/."""
import os, sys, math, re
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.join(HERE,"..")
sys.path.insert(0,HERE)
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from knob_render import render
import strobe_spec as S
ART=os.path.join(ROOT,"skin","art"); os.makedirs(ART,exist_ok=True)
W,H=1280,628
# ---- panel (VARIANT look) ----
BG=(36,34,30); RED=(224,58,46); LINE=(120,118,112); TXT=(236,234,228); OFF=(58,56,51)
FB='/usr/share/fonts/opentype/inter/Inter-Bold.otf'
f26=ImageFont.truetype(FB,26); f30=ImageFont.truetype(FB,30); f40=ImageFont.truetype(FB,40)
# ---- hexagon field palette (geometry colours: change HERE; the site's own colours were not readable, these are placeholders) ----
PCCOL=[(226,44,43),(200,80,46),(240,128,30),(241,169,67),(245,213,40),(166,206,57),(46,138,61),(92,180,230),(57,112,179),(40,52,150),(107,63,160),(162,61,155)]   # C..B: one colour per pitch class, sampled from the site
PCDARK=(0,0,0)
PAL=dict(
    field=BG,                    # field background: the same colour as the panels
    spoke=(52,42,30),            # the 12 spokes and the guide lines
    spiral=(78,62,42),           # the spiral line through the hexagons
    axis=(240,236,226),          # the D / Ab mirror axis (white dashes on the site)
    off_fill=(37,30,22), off_edge=(66,54,38), off_txt=(225,220,210),
    on_fill=(255,198,66), on_edge=(255,238,176), on_txt=(255,255,255),
    c_edge=(150,120,80),         # the C hexagons (start of each turn) get a lighter edge
    label=(200,184,150),         # turn / note labels around the field
    sel_fill=(37,30,22), sel_edge=(200,150,80), sel_on=(240,128,30),
)
def pctxt(pc): return (34,22,4) if pc in (3,4,5,7) else (255,255,255)
SS=4
def font(px): return ImageFont.truetype(FB,px)
def hex_pts(cx,cy,s): return [(cx+s*math.cos(math.radians(90+60*k)),cy-s*math.sin(math.radians(90+60*k))) for k in range(6)]
def hex_sprite(w,h,s,on,edge,lines=(),strong=False,pc=0):
    """RGBA w x h, a pointy-top hexagon of circumradius s in the middle, transparent outside; lines = [(text,px)]"""
    im=Image.new("RGBA",(w*SS,h*SS),(0,0,0,0)); d=ImageDraw.Draw(im)
    pts=[(x*SS,y*SS) for x,y in hex_pts(w/2,h/2,s)]
    fill=PCCOL[pc] if on else PAL["off_fill"]
    d.polygon(pts,fill=fill+(255,))
    if on:   # a lighter top half: the same top light as the panel
        top=Image.new("RGBA",im.size,(0,0,0,0)); dt=ImageDraw.Draw(top); dt.polygon(pts,fill=(255,255,255,70))
        mask=Image.new("L",im.size,0); ImageDraw.Draw(mask).rectangle([0,0,w*SS,int(h*SS*0.45)],fill=255)
        top.putalpha(Image.composite(top.getchannel("A"),Image.new("L",im.size,0),mask)); im=Image.alpha_composite(im,top); d=ImageDraw.Draw(im)
    col=tuple(min(255,c+60) for c in PCCOL[pc]) if on else (PAL["c_edge"] if strong else PAL["off_edge"])
    d.line(pts+[pts[0]],fill=col+(255,),width=int((3 if strong else 2)*SS),joint="curve")
    im=im.resize((w,h),Image.LANCZOS); d=ImageDraw.Draw(im)
    if lines:
        tot=sum(px for _,px in lines)+4*(len(lines)-1); y=h/2-tot/2
        for t,px in lines:
            d.text((w/2,y+px/2),t,font=font(px),fill=(pctxt(pc) if on else PAL["off_txt"])+(255,),anchor="mm"); y+=px+4
    return im
def polar_xy(a_deg,r,cx=S.CX,cy=S.CY): return cx+r*math.sin(math.radians(a_deg)), cy-r*math.cos(math.radians(a_deg))
def dashed(d,p0,p1,col,width=3,dash=14,gap=10):
    L=math.hypot(p1[0]-p0[0],p1[1]-p0[1]); ux,uy=(p1[0]-p0[0])/L,(p1[1]-p0[1])/L; t=0
    while t<L:
        e=min(t+dash,L); d.line([(p0[0]+ux*t,p0[1]+uy*t),(p0[0]+ux*e,p0[1]+uy*e)],fill=col,width=width); t+=dash+gap

FX,FY,FW,FH=S.FIELD
def field_image(view):
    """624 x 612 opaque picture of the field for one view (overview or part 1..6)"""
    im=Image.new("RGB",(FW,FH),PAL["field"]); d=ImageDraw.Draw(im)
    def L(p): return (p[0]-FX,p[1]-FY)
    d.rounded_rectangle([0,0,FW-1,FH-1],14,outline=PAL["spiral"],width=3)
    if view==0:
        rmax=S.OVK*(S.R0+83*S.DR)+S.S_OV
        for k in range(12):
            d.line([L(polar_xy(k*30,S.OVK*S.R0*0.55)),L(polar_xy(k*30,rmax+6))],fill=PAL["spoke"],width=2)
        d.line([L(ov) for ov in (S.ov_pos(n) for n in range(S.NHEX))],fill=PAL["spiral"],width=3)
        dashed(d,L(polar_xy(60,rmax+12)),L(polar_xy(240,rmax+12)),PAL["axis"],3)
        d.polygon([L(p) for p in hex_pts(S.CX,S.CY,S.OVK*S.R0-S.S_OV-4)],outline=PAL["off_edge"],width=3)   # the empty hexagon
        for p in range(12):
            x,y=L(polar_xy(p*30,rmax+26)); d.text((x,y),S.NOTE_NAMES[p],font=f26,fill=PAL["label"],anchor="mm")
    else:
        j=view-1; ns=[n for n in range(S.NHEX) if S.part_of(n)==j]
        for pc in (2*j,2*j+1):
            pts=[S.part_pos(12*k+pc) for k in range(S.NTURN)]
            ext=(pts[0][0]+(pts[0][0]-pts[1][0])*0.9,pts[0][1]+(pts[0][1]-pts[1][1])*0.9)
            d.line([L(ext)]+[L(p) for p in pts],fill=PAL["spoke"],width=3)
            if pc in (2,8):
                dashed(d,L(ext),L(pts[-1]),PAL["axis"],3)
        d.line([L(S.part_pos(n)) for n in ns if n%12==2*j],fill=PAL["spiral"],width=2)
        d.line([L(S.part_pos(n)) for n in ns if n%12==2*j+1],fill=PAL["spiral"],width=2)
        for k in range(S.NTURN):
            a=S.part_pos(12*k+2*j); b=S.part_pos(12*k+2*j+1)
            d.text((30,(a[1]+b[1])/2-FY),"T%d"%(k+1),font=f26,fill=PAL["label"],anchor="lm")
    return im

# ---------------- the panel: VARIANT's tiles, readouts, light ----------------
class Page:
    def __init__(s,n,title,barx=0):
        s.n=n; s.alb=Image.new('RGB',(W,H),BG); s.da=ImageDraw.Draw(s.alb)
        s.hm=Image.new('F',(W,H),0.0); s.dh=ImageDraw.Draw(s.hm); s.texts=[]; s.ctl=[]; s.lines=[]; s.seg=[]
        s.barx=barx
        if title is not None:
            s.da.rectangle([barx,0,W,54],fill=(24,23,20)); s.dh.rectangle([barx,0,W,54],fill=-4.0)
            s.T(barx+20,27,title,f40,TXT,'lm')
        if barx:   # the hexagon field's recess on the left
            s.dh.rounded_rectangle([FX-4,FY-4,FX+FW+4,FY+FH+4],16,fill=-6.0); s.da.rounded_rectangle([FX-4,FY-4,FX+FW+4,FY+FH+4],16,fill=PAL["field"])
    def T(s,x,y,t,f,fill=TXT,a='mm'): s.texts.append((x,y,t,f,fill,a))
    def raised(s,b,fill,r=8,h=14.0): s.da.rounded_rectangle(b,r,fill=fill); s.dh.rounded_rectangle(b,r,fill=h)
    def recessed(s,b,r=8,h=-6.0): s.dh.rounded_rectangle(b,r,fill=h)
    def readout(s,x,y,w,h,t=None,r=8):
        if w<=0: return
        s.recessed([x,y,x+w,y+h],r,-8.0); s.da.rounded_rectangle([x,y,x+w,y+h],r,fill=(20,19,17))
        if t: s.T(x+w/2,y+h/2,t,f26)
    def add(s,kind,key,x,y,w,h,label,label_on=None,font=None):
        s.ctl.append(dict(kind=kind,key=key,x=x,y=y,w=w,h=h,label=label,label_on=label_on or label,font=font or (f30 if len(label)<9 else f26)))
    def finish(s,on):
        alb=s.alb.copy(); da=ImageDraw.Draw(alb); hm=s.hm.copy(); dh=ImageDraw.Draw(hm); tx=list(s.texts)
        for c in s.ctl:
            if c['kind'] in ('ro','popup'): continue
            b=[c['x'],c['y'],c['x']+c['w'],c['y']+c['h']]
            da.rounded_rectangle(b,8,fill=RED if on else OFF); dh.rounded_rectangle(b,8,fill=14.0)
            tx.append((c['x']+c['w']/2,c['y']+c['h']/2,c['label_on'] if on else c['label'],c['font'],(255,255,255) if on else TXT,'mm'))
        a=np.asarray(alb).astype(float)/255
        red=np.all(np.asarray(alb)==np.array(RED),axis=2).astype(float)
        glow=ndi.gaussian_filter(red,9)[...,None]*np.array([.9,.12,.08])*0.55
        h=ndi.gaussian_filter(np.asarray(hm).astype(float),2.2)
        gy,gx=np.gradient(h); nx,ny=-gx*1.1,-gy*1.1; nl=np.sqrt(nx*nx+ny*ny+1); nx,ny,nz=nx/nl,ny/nl,1/nl
        Lv=np.array([0,-.5,.866]); Lv/=np.linalg.norm(Lv); Hh=Lv+np.array([0,0,1.]); Hh/=np.linalg.norm(Hh)
        ndl=np.clip(nx*Lv[0]+ny*Lv[1]+nz*Lv[2],0,1); ndh=np.clip(nx*Hh[0]+ny*Hh[1]+nz*Hh[2],0,1)
        flat=(.33+.10)+.52*Lv[2]; shade=((.33+.10*nz)+.52*ndl)/flat; spec=.10*ndh**38-.10*(Hh[2]**38)
        sh=ndi.shift(ndi.gaussian_filter(np.clip(h,0,None)/14,5),(5,0),order=1)
        out=a*shade[...,None]+spec[...,None]*.9
        out=out*(1-.45*np.clip(sh,0,1)[...,None]*(h<1)[...,None])+glow
        img=Image.fromarray((np.clip(out,0,1)*255+.5).astype(np.uint8)); d=ImageDraw.Draw(img)
        if s.title_bar(): d.line([s.barx,54,W,54],fill=LINE,width=2)
        for x,y,t,f,fill,an in tx: d.text((x,y),t,font=f,fill=fill,anchor=an)
        return img
    def title_bar(s): return any(t[2]=="STROBE" or t[3] is f40 for t in s.texts)

KR=58
def knob_lines(p,keys,names):
    cw=W/6
    for i,k in enumerate(keys): p.lines.append('knob cx=%d cy=%d r=%d label="%s" key=%s strip=art/knob.png frames=64 bw=212'%(int(cw*i+cw/2),120,KR,names[k],k))
def header(p,boxes):
    for x0,x1,t,k in boxes:
        p.readout(x0,8,x1-x0,38,t,6)
        if k: p.add('ro',k,x0,8,x1-x0,38,"")

NAMES={q["key"]:q["name"] for q in S.P}
NAMES.update(tempo="TEMPO",gate="GATE",vel="VELOCITY",human="HUMAN",oct="OCTAVE",ch="CHANNEL")
POPUPS={}   # key -> options
for q in S.P:
    if q["key"] in ("key","mode","span","len","reclen","recq","dir","croot","ctype","cdeg","cnote","style","astep","chain","rndamt","keys") or q["key"].startswith("rate"): POPUPS[q["key"]]=q["opts"]

def hex_pages():
    """HEX tab: field on the left (x 8..632), tiles on the right"""
    p=Page(1,None,barx=640); p.tab="HEX"
    for x0,x1,k in ((644,842,"tx_part"),(846,1136,"tx_key"),(1140,1272,"tx_rec")): p.readout(x0,8,x1-x0,38,None,6); p.add('ro',k,x0,8,x1-x0,38,"")
    # lamp strip: 12 pitch-class lamps, lit while a hexagon of that pitch class sounds
    for i in range(12): p.lines.append(('lamp',i,648+i*52,54))
    cols=[646,854,1062]; TW,TH=202,70; rows=[100+82*i for i in range(6)]
    def put(r,c,kind,key,label,lon=None):
        x,y=cols[c],rows[r]
        if kind=='ro' or kind=='popup': p.readout(x,y,TW,TH,None,8); p.add('ro',key,x,y,TW,TH,"")
        else: p.add(kind,key,x,y,TW,TH,label,lon,f30 if len(label)<9 else f26)
    put(0,0,'toggle','run',"RUN","RUNNING"); put(0,1,'toggle','rec',"REC","RECORDING"); put(0,2,'toggle','recplay',"REC PLAY","REC PLAYING")
    put(1,0,'toggle','touch',"ENTER","PLAY"); put(1,1,'toggle','zoomsel',"ZOOM","PICK PART"); put(1,2,'button','zoomout',"ZOOM OUT")
    put(2,0,'popup','key',""); put(2,1,'popup','mode',""); put(2,2,'popup','span',"")
    put(3,0,'button','apply',"APPLY"); put(3,1,'toggle','mirror',"MIRROR","MIRRORED"); put(3,2,'button','clear',"CLEAR ALL")
    put(4,0,'button','chain_l',"◄ 5TH"); put(4,1,'button','chain_r',"5TH ►"); put(4,2,'button','undo',"UNDO")
    put(5,0,'button','shift_l',"SHIFT ◄"); put(5,1,'button','shift_r',"SHIFT ►"); put(5,2,'ro','tx_now',"")
    p.q=("HEX","run,rec,recplay,touch,zoomsel,key,mode,span,chain_l,chain_r,apply,mirror"); return p
def clock_page():
    p=Page(2,"STROBE"); p.tab="CLOCK"
    header(p,[(380,560,"CLOCK",None),(580,790,None,"tx_bpm"),(810,1010,None,"tx_ch")])
    knob_lines(p,["tempo","gate","vel","human","oct","ch"],NAMES)
    tx,ty,tw,th=16,290,172,100
    p.add('toggle','run',tx,ty,tw,th,"RUN","RUNNING",f30); p.readout(tx+tw+16,ty,tw,th,None,8); p.add('ro','dir',tx+tw+16,ty,tw,th,"")
    p.readout(tx,ty+th+12,tw*2+16,th,None,8); p.add('ro','len',tx,ty+th+12,tw*2+16,th,"")
    p.add('button','shift_l',tx,ty+2*(th+12),tw,th,"SHIFT ◄",None,f30); p.add('button','shift_r',tx+tw+16,ty+2*(th+12),tw,th,"SHIFT ►",None,f30)
    p.recessed([384,ty-4,1264,ty+250],8,-6.0); p.da.rounded_rectangle([384,ty-4,1264,ty+250],8,fill=(30,28,25))
    p.T(396,ty+22,"TURN RATES  (one hand per turn: x2 against x3 = polyrhythm)",f26,TXT,'lm')
    for t in range(1,8):
        r,c=divmod(t-1,4); x=396+c*216; y=ty+52+r*92
        p.T(x+2,y+33,"TURN %d"%t,f26,TXT,'lm')
        p.readout(x+110,y,96,66,None,8); p.add('ro','rate%d'%t,x+110,y,96,66,"")
    p.add('toggle','sync',396+3*216,ty+52+92,206,66,"SYNC OFF","SYNC ON",f26)
    p.q=("CLOCK","tempo,gate,vel,human,oct,ch,run,dir,len,rate1,rate2,rate3,rate4,sync"); return p
def rec_page():
    p=Page(3,"STROBE"); p.tab="REC / MIDI"
    header(p,[(380,560,"REC / MIDI",None),(580,790,None,"tx_rec"),(810,1010,None,"tx_now")])
    tw,th=204,100; xs=[16+i*(tw+16) for i in range(5)]
    p.add('toggle','rec',xs[0],140,tw,th,"REC","RECORDING",f30); p.add('toggle','recplay',xs[1],140,tw,th,"REC PLAY","REC PLAYING",f26)
    p.add('button','clearrec',xs[2],140,tw,th,"CLEAR REC",None,f26); p.add('toggle','thru',xs[3],140,tw,th,"MIDI THRU","THRU ON",f26)
    p.add('toggle','touch',xs[4],140,tw,th,"ENTER","PLAY",f30)
    p.T(xs[0]+2,290,"REC LENGTH",f26,TXT,'lm'); p.readout(xs[0],310,tw,th,None,8); p.add('ro','reclen',xs[0],310,tw,th,"")
    p.T(xs[1]+2,290,"QUANTIZE",f26,TXT,'lm'); p.readout(xs[1],310,tw,th,None,8); p.add('ro','recq',xs[1],310,tw,th,"")
    p.add('button','randomize',xs[2],310,tw,th,"RANDOMIZE",None,f26)
    p.T(xs[3]+2,290,"RANDOM AMOUNT",f26,TXT,'lm'); p.readout(xs[3],310,tw,th,None,8); p.add('ro','rndamt',xs[3],310,tw,th,"")
    p.T(xs[4]+2,290,"PADS / KEYS",f26,TXT,'lm'); p.readout(xs[4],310,tw,th,None,8); p.add('ro','keys',xs[4],310,tw,th,"")
    p.q=("REC / MIDI","rec,recplay,thru,reclen,recq,touch,randomize,rndamt,keys"); return p

def preset_page():
    """PRESETS tab: the factory presets in a list (8 rows, paged), then the user's slots, then the empty slot to save into"""
    p=Page(4,"STROBE"); p.tab="PRESETS"
    header(p,[(380,560,"PRESETS",None),(580,1010,None,"tx_plinfo")])
    p.recessed([8,62,760,596],10,-6.0); p.da.rounded_rectangle([8,62,760,596],10,fill=(24,23,20))
    p.lines.append('list x=16 y=70 w=736 h=520 key=pl cols=1 rows=8 th=60 gap=4 tsize=28 tcolor=ece9e3 talign=left')
    p.lines.append('stepper cx=1017 cy=125 w=494 h=110 label="" key=pl_cur get=tx_plname prev=pl_prev next=pl_next tsize=30 tcolor=ece9e3')
    p.readout(770,70,494,110,None,8)
    p.add('button','pl_load',770,196,242,100,"LOAD",None,f30); p.add('button','pl_save',1022,196,242,100,"SAVE",None,f30)
    p.add('button','pl_del',770,312,494,100,"DELETE USER SLOT",None,f30)
    p.add('button','pl_up',770,428,242,110,"PAGE ▲",None,f30); p.add('button','pl_dn',1022,428,242,110,"PAGE ▼",None,f30)
    p.q=("PRESETS","pl_cur,pl_load,pl_save,pl_del,pl_prev,pl_next,pl_up,pl_dn"); return p
def chord_page():
    """CHORDS / PLAY tab: quick chord, diatonic chord, chord on every note, play style (arp / block), boomerang, chained scales, undo"""
    p=Page(5,"STROBE"); p.tab="CHORDS"
    header(p,[(380,560,"CHORDS",None),(580,790,None,"tx_chord"),(810,1100,None,"tx_key")])
    TW,TH=240,96; X=[16+i*252 for i in range(5)]; Y=[90+i*136 for i in range(4)]
    def pop(r,c,key,label): p.T(X[c]+2,Y[r]-16,label,f26,TXT,'lm'); p.readout(X[c],Y[r],TW,TH,None,8); p.add('ro',key,X[c],Y[r],TW,TH,"")
    def btn(r,c,kind,key,label,lon=None): p.add(kind,key,X[c],Y[r],TW,TH,label,lon,f30 if len(label)<12 else f26)
    pop(0,0,'croot',"CHORD ROOT"); pop(0,1,'ctype',"CHORD TYPE"); btn(0,2,'button','chord_set',"CHORD SET"); btn(0,3,'button','chord_add',"CHORD ADD"); pop(0,4,'span',"ON TURNS")
    pop(1,0,'cdeg',"DEGREE OF KEY"); btn(1,1,'toggle','c7',"TRIAD","SEVENTH"); btn(1,2,'button','chord_dia',"DIATONIC"); pop(1,3,'cnote',"CHORD ON NOTE"); btn(1,4,'button','erase_span',"ERASE TURNS")
    pop(2,0,'style',"PLAY STYLE"); pop(2,1,'astep',"ARP STEP"); pop(2,2,'dir',"DIRECTION"); pop(2,3,'chain',"CHAINED SCALES"); btn(2,4,'toggle','mirror',"MIRROR","MIRRORED")
    btn(3,0,'button','undo',"UNDO"); btn(3,1,'button','redo',"REDO"); btn(3,2,'button','clear',"CLEAR ALL"); btn(3,3,'toggle','run',"RUN","RUNNING"); pop(3,4,'key',"KEY")
    p.q=("CHORDS","croot,ctype,chord_set,chord_add,cdeg,c7,chord_dia,cnote,style,astep,dir,chain"); return p
def sprite_names():
    return dict(ov=("hov","hov_on"),ovc=("hovc","hovc_on"))
def main():
    pages=[hex_pages(),chord_page(),clock_page(),rec_page(),preset_page()]
    # knob strip
    fr=[render((225/255,225/255,233/255),-135+270*i/63).resize((116,116),Image.LANCZOS) for i in range(64)]
    bgc=BG
    st=Image.new('RGB',(126,126*64),bgc)
    for i,f in enumerate(fr): st.paste(f,(5,126*i+5))
    st.save(os.path.join(ART,"knob.png"))
    # ---- hexagon sprites ----
    ob=2*S.S_OV
    for pc in range(12):
        for on in (0,1):
            hex_sprite(ob,ob,S.S_OV,on,None,(),pc==0,pc).save(os.path.join(ART,"hov%d%s.png"%(pc,"_on" if on else "")))
    ZS=34; zb=2*ZS+2
    for n in range(S.NHEX):
        lab=[(S.NOTE_NAMES[n%12],30),("T%d"%(n//12+1),26)]
        for on in (0,1): hex_sprite(zb,zb,ZS,on,None,lab,n%12==0,n%12).save(os.path.join(ART,"hz%d%s.png"%(n,"_on" if on else "")))
    # lamps
    for p in range(12):
        for on in (0,1):
            im=Image.new("RGBA",(50,38),(0,0,0,0)); d=ImageDraw.Draw(im)
            d.rounded_rectangle([0,0,49,37],8,fill=(PCCOL[p] if on else (20,19,17))+(255,),outline=(tuple(min(255,c+60) for c in PCCOL[p]) if on else (70,68,62))+(255,),width=2)
            d.text((25,19),S.NOTE_NAMES[p],font=f26,fill=(pctxt(p) if on else (150,148,140))+(255,),anchor="mm")
            im.save(os.path.join(ART,"lamp%d%s.png"%(p,"_on" if on else "")))
    # zoom-part selectors (over the overview while ZOOM is on)
    SW,SH=120,64
    for j in range(6):
        for on in (0,1):
            im=Image.new("RGBA",(SW,SH),(0,0,0,0)); d=ImageDraw.Draw(im)
            d.rounded_rectangle([0,0,SW-1,SH-1],14,fill=(PAL["sel_on"] if on else PAL["sel_fill"])+(235,),outline=PAL["sel_edge"]+(255,),width=3)
            d.text((SW/2,SH/2),S.PART_NAMES[j],font=f26,fill=((255,255,255) if on else (240,236,226))+(255,),anchor="mm")
            im.save(os.path.join(ART,"zsel%d%s.png"%(j+1,"_on" if on else "")))
    # field pictures: one per view
    for v in range(7): field_image(v).save(os.path.join(ART,"fv%d.png"%v))
    conf=["label_scale=1.7","scale_names=1","art_css=art.css",""]
    cmap=[]   # (tab,view,type,key,x,y,w,h,label,px)
    for p in pages:
        off=p.finish(False); on=p.finish(True)
        off.save(os.path.join(ART,"bg%d.png"%p.n))
        conf.append("[tab %s]"%p.q[0]); conf.append("art file=art/bg%d.png fit=stretch"%p.n)
        if p.n==1:
            for v in range(7): conf.append("art file=art/fv%d.png x=%d y=%d w=%d h=%d fit=stretch when=view:%d"%(v,FX,FY,FW,FH,v))
        for c in p.ctl:
            if c['kind'] in ('ro','popup'): continue
            nm="p%d_%s"%(p.n,c['key']); box=(c['x'],c['y'],c['x']+c['w'],c['y']+c['h'])
            off.crop(box).save(os.path.join(ART,nm+".png")); on.crop(box).save(os.path.join(ART,nm+"_on.png"))
        for line in p.lines:
            if isinstance(line,str): conf.append(line)
            elif line[0]=='lamp':
                _,i,x,y=line
                conf.append('picture x=%d y=%d w=50 h=38 key=lamp_%d files="art/lamp%d.png,art/lamp%d_on.png"'%(x,y,i,i,i)); cmap.append((p.tab,"all","lamp","lamp_%d"%i,x,y,50,38,S.NOTE_NAMES[i],26))
        for c in p.ctl:
            cx=c['x']+c['w']//2; cy=c['y']+c['h']//2; nm="art/p%d_%s"%(p.n,c['key'])
            if c['kind']=='ro' and c['key'] in POPUPS:
                conf.append('popup cx=%d cy=%d w=%d h=%d label="" key=%s options="%s" tsize=%d tcolor=ece9e3'%(cx,cy,c['w']-8,c['h']-8,c['key'],",".join(POPUPS[c['key']]),30 if c['w']>150 else 26))
                cmap.append((p.tab,"all","popup",c['key'],c['x'],c['y'],c['w'],c['h'],"(value)",30 if c['w']>150 else 26)); continue
            if c['kind']=='ro':
                conf.append('readout cx=%d cy=%d w=%d h=%d label="" key=%s tsize=%d tcolor=ece9e3'%(cx,cy,c['w']-8,c['h']-8,c['key'],26 if c['h']<60 else 30))
                cmap.append((p.tab,"all","readout",c['key'],c['x'],c['y'],c['w'],c['h'],"(live text)",26 if c['h']<60 else 30)); continue
            conf.append('%s cx=%d cy=%d w=%d h=%d ns=0 label="" key=%s img=%s.png img_on=%s_on.png'%(c['kind'],cx,cy,c['w'],c['h'],c['key'],nm,nm))
            cmap.append((p.tab,"all",c['kind'],c['key'],c['x'],c['y'],c['w'],c['h'],c['label'],26 if c['font']==f26 else 30))
        if p.n==1:
            # hexagons: overview (view 0) and the six part views; selectors last so they sit on top
            for n in range(S.NHEX):
                x,y=S.ov_pos(n); c='c' if n%12==0 else ''
                conf.append('toggle cx=%d cy=%d w=%d h=%d ns=0 label="" key=hx_%d img=art/hov%d.png img_on=art/hov%d_on.png when=view:0'%(round(x),round(y),ob,ob,n,n%12,n%12))
                cmap.append((p.tab,"OVERVIEW","hex","hx_%d"%n,round(x)-S.S_OV,round(y)-S.S_OV,ob,ob,"%s T%d"%(S.NOTE_NAMES[n%12],n//12+1),0))
            for n in range(S.NHEX):
                x,y=S.part_pos(n); v=S.part_of(n)+1
                conf.append('toggle cx=%d cy=%d w=%d h=%d ns=0 label="" key=hx_%d img=art/hz%d.png img_on=art/hz%d_on.png when=view:%d'%(round(x),round(y),zb,zb,n,n,n,v))
                cmap.append((p.tab,"PART %d"%v,"hex","hx_%d"%n,round(x)-zb//2,round(y)-zb//2,zb,zb,"%s T%d"%(S.NOTE_NAMES[n%12],n//12+1),30))
            for j in range(6):
                a=60*j+15; x,y=polar_xy(a,150)
                conf.append('button cx=%d cy=%d w=%d h=%d ns=0 label="" key=zsel%d img=art/zsel%d.png img_on=art/zsel%d_on.png when=zoomsel:1'%(round(x),round(y),SW,SH,j+1,j+1,j+1))
                cmap.append((p.tab,"OVERVIEW+ZOOM","button","zsel%d"%(j+1),round(x)-SW//2,round(y)-SH//2,SW,SH,S.PART_NAMES[j],26))
        if p.n==4:
            cmap.append((p.tab,"all","list","pl_1..pl_8",16,70,736,520,"(rows: 001.. factory, then USER, then EMPTY)",28))
            cmap.append((p.tab,"all","stepper","pl_cur",770,70,494,110,"(selected name; arrows step 1, data wheel and Q-Link 1 scroll)",30))
        if p.n in (2,):
            for k in KNOB_CM(p): cmap.append(k)
        conf.append('qlinks "%s" = %s'%p.q); conf.append("")
    open(os.path.join(ROOT,'skin','art.css'),'w').write(':root { --seg-size: 26px; }\n.seg-tx { font-weight: 700; letter-spacing: 0; }\n')
    conf=[re.sub(r"\b(cy|y)=(\d+)",lambda m:"%s=%d"%(m.group(1),int(m.group(2))+86),l) for l in conf]   # plugin area starts 86 px down
    open(os.path.join(ROOT,"skin","layout.conf"),"w").write("\n".join(conf)+"\n")
    # ---- control map + numbered overlays ----
    LM=os.path.join(ROOT,"skin","layout_map"); os.makedirs(LM,exist_ok=True)
    rows=["id,tab,view,type,key,x,y,w,h,printed_label,label_px"]; fnt=ImageFont.truetype(FB,16)
    for i,c in enumerate(cmap): rows.append('%d,%s,%s,%s,%s,%d,%d,%d,%d,"%s",%d'%(i+1,c[0],c[1],c[2],c[3],c[4],c[5],c[6],c[7],str(c[8]).replace('"',''),c[9]))
    open(os.path.join(LM,"controls.csv"),"w").write("\n".join(rows)+"\n")
    def overlay(name,base,items,off=(0,0)):
        ov=base.convert('RGB'); d=ImageDraw.Draw(ov)
        for i,c in items:
            x,y,w,h=c[4]-off[0],c[5]-off[1],c[6],c[7]; d.rectangle([x,y,x+w,y+h],outline=(0,255,255),width=1); d.text((x+2,y+1),str(i+1),font=fnt,fill=(255,255,0))
        ov.save(os.path.join(LM,name))
    for p in pages:
        base=Image.open(os.path.join(ART,"bg%d.png"%p.n))
        if p.n==1: base=base.copy(); base.paste(Image.open(os.path.join(ART,"fv0.png")),(FX,FY))
        overlay("overlay_%s.png"%p.tab.replace(" / ","_").replace(" ","_"),base,[(i,c) for i,c in enumerate(cmap) if c[0]==p.tab and c[1] in ("all","OVERVIEW")])
    for v in range(1,7):
        base=Image.open(os.path.join(ART,"bg1.png")).copy(); base.paste(Image.open(os.path.join(ART,"fv%d.png"%v)),(FX,FY))
        overlay("overlay_HEX_part%d.png"%v,base,[(i,c) for i,c in enumerate(cmap) if c[0]=="HEX" and (c[1]=="all" or c[1]=="PART %d"%v)])
    print("tabs",len(pages),"conf lines",len(conf),"controls",len(cmap))
def KNOB_CM(p):
    out=[]
    for i,k in enumerate(["tempo","gate","vel","human","oct","ch"]): out.append((p.tab,"all","knob",k,int(W/6*i+W/12)-58,120-58,116,116,"%s (live name 35.7 px, value 37.4 px)"%NAMES[k],36))
    return out
if __name__=="__main__": main()
