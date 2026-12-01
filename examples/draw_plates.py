"""Draw the ORIGINAL Tide Marks plates. Optional art tool: Pillow 13.0.

Coordinates are all authored here. No external art, typeface, or font file.
The EPUB builder uses the committed PNGs and only the Python standard library.
"""
from math import cos, sin, pi
from pathlib import Path
from PIL import Image, ImageDraw
import sys

W, H, S = 720, 400, 2
INK, NIGHT, SEA, DEEP, FOAM = "#123c41", "#172f32", "#487d76", "#2f605e", "#bbd2be"
PAPER, BONE, LIGHT, BRASS, SUN, RUST = "#f3e8cf", "#dfd4b8", "#fff6df", "#c69e61", "#efb658", "#ad543a"


class Plate:
    def __init__(self, bg):
        self.im = Image.new("RGB", (W*S,H*S), bg)
        self.d = ImageDraw.Draw(self.im)
    def line(self, pts, c, w=1):
        self.d.line([(round(x*S),round(y*S)) for x,y in pts], fill=c,width=round(w*S),joint="curve")
    def poly(self, pts, c):
        self.d.polygon([(round(x*S),round(y*S)) for x,y in pts],fill=c)
    def box(self,x0,y0,x1,y1,c):
        self.poly([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],c)
    def dot(self,x,y,r,c):
        self.d.ellipse(tuple(round(a*S) for a in (x-r,y-r,x+r,y+r)),fill=c)
    def ring(self,x,y,r,c,w):
        self.d.ellipse(tuple(round(a*S) for a in (x-r,y-r,x+r,y+r)),outline=c,width=round(w*S))
    def wave(self,y,amp,phase,color,w=2,shift=0):
        self.line([(x,y+amp*sin(x/58+phase)+4*sin(x/22+phase)+shift*x/W) for x in range(-5,W+7,4)],color,w)
    def finish(self,k,dark):
        a=FOAM if dark else DEEP
        for x,y in ((24,23),(696,23),(24,377),(696,377)):
            sx=1 if x<100 else -1;sy=1 if y<100 else -1
            self.line([(x+11*sx,y),(x,y),(x,y+11*sy)],a,1.3)
        # Numeric plate cartouche, hand-drawn seven-segment glyphs, two digits.
        self.box(36,32,95,66,NIGHT)
        seg=[((0,0),(9,0)),((9,0),(9,9)),((9,9),(9,18)),((0,18),(9,18)),
             ((0,9),(0,18)),((0,0),(0,9)),((0,9),(9,9))]
        codes=("abcdef","bc","abged","abgcd","fgbc","afgcd","afegcd","abc","abcdefg","abfgcd")
        for at,n in enumerate((0,k)):
            for c in codes[n]:
                (x,y),(u,v)=seg[ord(c)-97]; ox=48+at*20
                self.line([(x+ox,y+40),(u+ox,v+40)],SUN,1.8)
        return self.im.resize((W,H),Image.Resampling.LANCZOS)


def datum():
    p=Plate(NIGHT)
    # Masonry courses terminate at the stepped outer edge of the landing.
    pts=[(0,105),(186,105),(186,78),(480,78),(480,100),(604,100),(604,172),(668,172),(668,400),(0,400)]
    p.poly(pts,BONE)
    for y in (146,199,252,305,358):
        p.line([(0,y),(603 if y<172 else 667,y)],"#b1a98f",2)
    for row,y in enumerate(range(147,360,53)):
        for x in range(72+row%2*65,650,128):p.line([(x,y),(x,y+49)],"#b1a98f",2)
    cx,cy=347,228
    p.dot(cx+5,cy+7,111,"#9e9478");p.dot(cx,cy,111,INK);p.dot(cx,cy,102,BRASS);p.ring(cx,cy,90,LIGHT,2);p.ring(cx,cy,79,INK,2)
    for n in range(36):
        a=n*pi/18; r=74 if n%3==0 else 81
        p.line([(cx+r*cos(a),cy+r*sin(a)),(cx+87*cos(a),cy+87*sin(a))],INK,1.5)
    p.line([(cx-42,cy),(cx+43,cy)],INK,4);p.line([(cx,cy-43),(cx,cy+43)],INK,4);p.dot(cx,cy,7,RUST)
    for x,y in ((289,166),(405,166),(289,290),(405,290)):p.dot(x,y,5,NIGHT);p.line([(x-2,y),(x+2,y)],PAPER,1)
    return p.finish(1,False)


def float_plate(revised):
    p=Plate(PAPER)
    p.box(0,0,W,122,BONE);p.box(0,177,W,H,SEA)
    for y in (158,178,195,234,277,320,357):p.wave(y,7,.5,FOAM if y<225 else DEEP)
    p.poly([(0,146),(129,141),(189,159),(222,150),(287,171),(0,200)],"#8e8c75")
    # Cutaway standpipe with a coloured float: revised plate lifts waterline by two divisions.
    p.box(301,54,450,362,INK);p.box(312,62,437,349,LIGHT)
    lvl=198 if revised else 243
    p.box(312,lvl,437,349,SEA)
    for y in range(lvl+15,342,21):p.line([(314,y),(435,y+2)],FOAM,1)
    p.box(364,57,371,lvl,BRASS);p.box(303,50,448,62,BRASS)
    p.poly([(336,lvl-11),(350,lvl-20),(389,lvl-20),(409,lvl-10),(399,lvl+8),(344,lvl+8)],RUST)
    p.line([(345,lvl-10),(402,lvl-10)],SUN,3)
    p.line([(454,lvl),(559,lvl)],SUN,4);p.dot(560,lvl,5,INK)
    for n in range(11):
        y=307-n*21;p.line([(423,y),(438 if n%2 else 432,y)],INK,2)
    return p.finish(2,False)


def scale_plate():
    p=Plate(INK)
    for i in range(0,430,32):p.wave(i,8,1.5,DEEP,1.3,18)
    # A measure laid diagonally, with alternating tooth widths. Straight left edge is the reference.
    a,b=(175,350),(497,58); vx,vy=b[0]-a[0],b[1]-a[1]; dx,dy=58,64
    p.poly([a,b,(b[0]+dx,b[1]+dy),(a[0]+dx,a[1]+dy)],PAPER)
    for n in range(20):
        t=n/20;u=(n+.63)/20; s=.75 if n%5==0 else .48 if n%2==0 else .28
        p.poly([(a[0]+vx*t,a[1]+vy*t),(a[0]+vx*u,a[1]+vy*u),
                (a[0]+vx*u+dx*s,a[1]+vy*u+dy*s),(a[0]+vx*t+dx*s,a[1]+vy*t+dy*s)],RUST if n%5==0 else NIGHT)
    for x,y in ((260,324),(501,105)):p.dot(x,y,6,BRASS)
    p.line([(120,192),(222,192),(312,238)],FOAM,2);p.dot(116,192,4,SUN)
    return p.finish(3,True)


def transect():
    p=Plate(BONE)
    def coast(y):return [(x,y+28*sin(x/115)+16*sin(x/54)) for x in range(-4,728,4)]
    p.poly([(0,H),(0,210),*coast(225),(W,H)],SEA)
    for y in (80,103,127,150,177,200):p.line(coast(y),"#b1a78a",1.5)
    for y in (228,250,274,308,342,378):p.line(coast(y),FOAM if y<276 else DEEP,1.5)
    pts=[(116,84),(581,311)]
    p.line(pts,INK,6);p.line(pts,SUN,2)
    for i in range(6):
        x=116+i*93;y=84+i*45.4;p.dot(x,y,8,INK);p.dot(x,y,4,PAPER)
    return p.finish(4,False)


def badge():
    p=Plate(NIGHT)
    cx,cy=360,201;p.ring(cx,cy,146,DEEP,2);p.dot(cx,cy,128,SEA);p.ring(cx,cy,113,PAPER,2)
    for n in range(36):
        a=n*pi/18
        p.line([(cx+132*cos(a),cy+132*sin(a)),(cx+(141 if n%3==0 else 136)*cos(a),cy+(141 if n%3==0 else 136)*sin(a))],BRASS,1.5)
    p.poly([(312,258),(340,145),(376,145),(407,258)],PAPER);p.poly([(324,212),(331,183),(386,183),(392,212)],RUST)
    p.box(337,122,379,151,NIGHT);p.box(345,129,371,144,SUN);p.poly([(328,123),(358,97),(388,123)],NIGHT)
    p.line([(285,260),(430,260)],LIGHT,4)
    for i in range(3): p.line([(301+i*4,270+i*7),(360,273+i*7),(414-i*4,270+i*7)],BRASS,2)
    return p.finish(5,True)


def mark():
    p=Plate(PAPER)
    p.box(0,238,720,400,BONE)
    # A perforated pair of slip tags, used as intentionally indistinguishable occurrences.
    for i,(x,y,col) in enumerate(((233,135,SEA),(349,179,RUST))):
        p.poly([(x,y),(x+107,y-32),(x+151,y+2),(x+143,y+49),(x+32,y+83)],col)
        p.dot(x+112,y+13,11,PAPER);p.dot(x+112,y+13,6,NIGHT)
        p.line([(x+22,y+28),(x+73,y+13)],PAPER,3);p.line([(x+28,y+41),(x+64,y+30)],PAPER,2)
    p.line([(345,148),(370,115),(435,111),(477,132),(488,157),(461,192)],INK,4)
    return p.finish(6,False)


def leadline():
    p=Plate(SEA)
    for y in range(77,390,34):p.wave(y,8,2,DEEP,2)
    p.line([(352,0),(352,170)],PAPER,8)
    for y in range(0,162,13):p.line([(348,y),(356,y+8)],BRASS,2)
    p.ring(352,180,16,NIGHT,6)
    p.poly([(335,192),(370,192),(398,295),(376,326),(328,326),(306,295)],NIGHT)
    p.poly([(336,197),(352,197),(339,308),(318,294)],BRASS)
    p.line([(378,325),(512,325),(560,297)],PAPER,2);p.dot(562,296,5,SUN)
    return p.finish(7,True)


def vane():
    p=Plate(PAPER);p.box(0,216,W,H,FOAM)
    for n in range(5):p.line([(48,136+n*24),(159+n*18,136+n*24),(213+n*12,123+n*24)],SEA,2)
    p.box(352,123,364,340,INK);p.poly([(272,345),(445,345),(422,329),(291,329)],BRASS)
    p.line([(220,153),(543,153)],INK,7)
    p.poly([(215,153),(265,129),(265,178)],RUST)
    p.poly([(450,153),(529,104),(552,104),(535,153),(552,200),(529,200)],BRASS)
    p.dot(358,153,12,NIGHT);p.dot(358,153,5,PAPER)
    return p.finish(8,False)


if __name__ == "__main__":
    to=Path(sys.argv[1]);to.mkdir(parents=True,exist_ok=True)
    for name,im in {"datum":datum(),"float":float_plate(False),"float-revised":float_plate(True),"scale":scale_plate(),
                    "transect":transect(),"badge":badge(),"mark":mark(),"leadline":leadline(),"vane":vane()}.items():
        im.save(to/(name+".png"))
