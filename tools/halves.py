#!/usr/bin/env python3
"""画像を左右（縦長なら上下）半分ずつにして cache/v/ に出す。 uv run --with pillow python tools/halves.py <画像名>…"""
import sys,pathlib
from PIL import Image
R=pathlib.Path(__file__).resolve().parent.parent; V=R/'cache/v'; V.mkdir(exist_ok=True)
for n in sys.argv[1:]:
    im=Image.open(R/'cache/img'/n).convert('RGB'); W,H=im.size
    P=[(0,0,W*52//100,H),(W*48//100,0,W,H)] if W>H else [(0,0,W,H*52//100),(0,H*48//100,W,H)]
    for k,b in zip('ab',P):
        c=im.crop(b); s=min(1,1800/max(c.size)); p=V/f"{n.split('.')[0]}{k}.jpg"; c.resize((int(c.width*s),int(c.height*s)),Image.LANCZOS).save(p,quality=88); print(p,c.size)
