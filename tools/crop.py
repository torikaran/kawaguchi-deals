#!/usr/bin/env python3
"""チラシの一部を切り出して見る。 uv run --with pillow python tools/crop.py <出力.png> <画像名> x0 y0 x1 y1（千分率）"""
import sys,pathlib
from PIL import Image
R=pathlib.Path(__file__).resolve().parent.parent
o,n,*b=sys.argv[1:]; im=Image.open(R/'cache/img'/n).convert('RGB'); W,H=im.size
x0,y0,x1,y1=map(int,b) if b else (0,0,1000,1000)
im=im.crop((x0*W//1000,y0*H//1000,x1*W//1000,y1*H//1000)); s=min(1,1900/max(im.size)); im.resize((int(im.width*s),int(im.height*s))).save(o)
