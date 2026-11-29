#!/usr/bin/env python3
"""Compose preview pictures of STROBE's pages from the generated art (docs/img). MPC draws the live values on the device."""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.join(HERE,"..")
sys.path.insert(0,HERE)
from PIL import Image
import strobe_spec as S
ART=os.path.join(ROOT,"skin","art"); OUT=os.path.join(ROOT,"docs","img"); os.makedirs(OUT,exist_ok=True)
FX,FY,FW,FH=S.FIELD
def lit_major(turns=(2,)):
    return {12*k+p for k in turns for p in (0,2,4,5,7,9,11)}
def hexpage(view,lit,sel=False,name="x"):
    im=Image.open(os.path.join(ART,"bg1.png")).convert("RGBA")
    im.paste(Image.open(os.path.join(ART,"fv%d.png"%view)),(FX,FY))
    for n in range(S.NHEX):
        on=n in lit
        if view==0:
            x,y=S.ov_pos(n); sp=Image.open(os.path.join(ART,"hov%d%s.png"%(n%12,"_on" if on else ""))); 
        elif S.part_of(n)+1==view:
            x,y=S.part_pos(n); sp=Image.open(os.path.join(ART,"hz%d%s.png"%(n,"_on" if on else "")))
        else: continue
        im.alpha_composite(sp.convert("RGBA"),(round(x-sp.width/2),round(y-sp.height/2)))
    if sel:
        import math
        for j in range(6):
            sp=Image.open(os.path.join(ART,"zsel%d.png"%(j+1))).convert("RGBA"); a=math.radians(60*j+15)
            im.alpha_composite(sp,(round(S.CX+150*math.sin(a)-sp.width/2),round(S.CY-150*math.cos(a)-sp.height/2)))
    for i in range(12):
        sp=Image.open(os.path.join(ART,"lamp%d%s.png"%(i,"_on" if i in (0,4,7) else ""))).convert("RGBA"); im.alpha_composite(sp,(648+i*52,54))
    im.convert("RGB").save(os.path.join(OUT,name+".png"))
lit=lit_major((1,2,3))
hexpage(0,lit,False,"hex_overview"); hexpage(0,lit,True,"hex_zoom_select")
hexpage(1,lit,False,"hex_part1"); hexpage(2,lit,False,"hex_part2")
for n,nm in ((2,"clock"),(3,"rec_midi")): Image.open(os.path.join(ART,"bg%d.png"%n)).save(os.path.join(OUT,nm+".png"))
print("previews written")
