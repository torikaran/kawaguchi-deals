#!/usr/bin/env python3
"""値段の読み間違い・作り話を見つける。前に公開した後に足した特売の税抜・税込が、その店のチラシの文字起こしに出てくるかを見る。
python3 -I tools/check_prices.py        … 足した行だけ
python3 -I tools/check_prices.py all    … 全部の行"""
import json,re,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parent.parent
L=[l for l in (R/'data/deals.jsonl').read_text().splitlines() if l.strip()]
old=set() if 'all' in sys.argv else set(subprocess.run(['git','-C',str(R),'show','HEAD:data/deals.jsonl'],capture_output=True,text=True).stdout.splitlines())
days=sorted((R/'cache').glob('2*/index.json')); txt={}
for p in days:
    for e in json.loads(p.read_text()):
        for f in e['flyers']:
            for x in f['files']:
                t=R/f'cache/txt/{x}.txt'
                if t.exists(): txt.setdefault(e['id'],{})[x]=t.read_text()
NUM=re.compile(r'\d[\d,]*(?:\.\d+)?')
nums={s:{n.replace(',','') for t in v.values() for l in t.splitlines() for n in NUM.findall(l.split(' ',3)[-1])} for s,v in txt.items()}
def has(s,v): 
    n=nums.get(s,set()); return f'{v:g}' in n or f'{v:.2f}' in n
bad=[];k=0
for l in L:
    if l in old: continue
    d=json.loads(l)
    if d.get('unverified'): continue
    for s in d['stores']:
        k+=1
        if not(has(s,d['price']) or has(s,d['tax'])) and not d.get('seen'): bad.append(f"{s} {d['item']} 税抜{d['price']} 税込{d['tax']}")
if bad: sys.exit(f'NG {len(bad)}件（{k}件中）：この値段がその店のチラシの文字起こしに見つからない。画像を拡大して確かめ、違えば直す。画像で合っていれば、その行に "seen":true を足す\n'+'\n'.join(bad))
print(f'OK 足した{k}件の値段は、全部その店のチラシにある')
