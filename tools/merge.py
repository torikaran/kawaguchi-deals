#!/usr/bin/env python3
"""Geminiの読み取り（JSON）を検査して data/ に足す。おかしい物は足さずに「保留」に書く。
python3 tools/merge.py <読み取り.json>"""
import json,re,sys,datetime,difflib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent)); import check_prices as C
R=C.R; DAY=sorted((R/'cache').glob('2*/index.json'))[-1].parent; IDX=json.loads((DAY/'index.json').read_text())
CATS=json.loads((R/'data/criteria.json').read_text())['cats']
J=json.loads(Path(sys.argv[1]).read_text()); nums=C.load(); hold=[]; D=datetime.date.fromisoformat
where={}; name={}
for e in IDX:
    name[e['id']]=e['name']
    for f in e['flyers']:
        for x in f['files']: where.setdefault(x,[]); e['id'] in where[x] or where[x].append(e['id'])
old=[json.loads(l) for l in (R/'data/deals.jsonl').read_text().splitlines() if l.strip()]
SHELL=re.compile(r'えび|海老|エビ|シュリンプ|かに|がに|カニ|ガニ|あさり|しじみ|はまぐり|ほたて|帆立|ホタテ|牡蠣|たこ|タコ|蛸|いか|イカ|なまこ|数の子|いくら|イクラ|たらこ|明太子|しらす|盛合せ|盛り合わせ|点盛|セット|種盛')
OFFAL=re.compile(r'内臓|もつ|モツ|ホルモン|レバー|ハツ|タン[（ 味煮塩]|タン$|砂肝|なんこつ|軟骨|味付|漬|から揚げ（|唐揚げ（|カツ（|コロッケ|煮込')
def clean(d,ids,x):
    """1件を直す。だめなら理由の文字を返す"""
    try: d=dict(cat=d['cat'],item=re.sub(r'\s+',' ',str(d['item'])).strip()[:60],size=str(d.get('size') or '1点')[:24],price=float(d['price']),tax=d.get('tax'),g=d.get('g'),**{'from':d['from'],'to':d['to']},note=str(d.get('note') or '')[:80],kind=d.get('kind'),per=d.get('per'))
    except (KeyError,TypeError,ValueError): return '項目が足りない'
    if d['cat'] not in CATS: return '分類が違う'
    d['tax']=float(d['tax']) if d['tax'] else round(d['price']*1.08,2)
    if abs(d['tax']-d['price']*1.08)>=1.01: return f"税込が合わない（{d['price']:g}／{d['tax']:g}）"
    try: a,b=D(d['from']),D(d['to'])
    except ValueError: return '日付が読めない'
    if a>b or (b-a).days>45: return '期間がおかしい'
    if b<D(DAY.name): return None
    c=d['cat']
    if c.startswith(('pork','chicken')) and OFFAL.search(d['item']): return '内臓・味付けの肉'
    if c.startswith('fish') and SHELL.search(d['item']): c=d['cat']='other'; d['kind']='魚介'; d['g']=None
    if c=='egg' and '10' not in d['size']+d['item']: return '10個入りでない卵'
    if c=='rice' and '5kg' not in (d['size']+d['item']).lower().replace(' ',''): c=d['cat']='other'; d['kind']='米'
    if re.search(r'100\s*g(当|$)',d['size']) and c!='other': d['g']=100
    if CATS[c].get('per')=='100g':
        if d['g']:
            d['g']=float(d['g']); u=d['price']/d['g']*100
            if not 35<=u<=3000: return f'100g {u:.0f}円はおかしい'
        elif not d['per']: d['per']=d['size']
    else: d['g']=d['per']=None
    if c=='other': d['kind']={'日配':'日配・その他','その他':'日配・その他',None:'日配・その他'}.get(d['kind'],d['kind'])
    else: d['kind']=None
    d['stores']=[s for s in ids if not(s=='jm-hatogaya' and (d['cat'].startswith('pork') or ('豚' in d['item'] and d['cat']!='processed')))]
    if not d['stores']: return None        # ジャパンミートの豚肉は載せない決まり
    bad=[s for s in d['stores'] if not C.has(nums,s,d)]
    if bad: return '値段がチラシの文字に見つからない'
    return d
sim=lambda a,b: difflib.SequenceMatcher(None,re.sub(r'[（(].*?[)）]|\s','',a),re.sub(r'[（(].*?[)）]|\s','',b)).ratio()
chain=lambda s:name.get(s,s).split(' ')[0]
def same(a,b):
    return a['cat']==b['cat'] and abs(a['price']-b['price'])<.5 and a['from']<=b['to'] and b['from']<=a['to'] and (a['cat']!='other' or sim(a['item'],b['item'])>.4) and (a['cat']=='other' or sim(a['item'],b['item'])>.25)
new=[]; done=[]
SKIP=re.compile(r'ケーキ|ギフト|お歳暮|お年賀|ボーナスポイント|宅配|ペット|化粧|スキン|ニベア|洗剤|おむつ|ビール|予告|予約')
ptx=lambda t:re.findall(r'(\d+)倍',t)
for x,j in J.items():
    if not j or x not in where: continue
    done.append(x); ids=where[x]
    for u in j.get('unsure') or []: hold.append(f'{x} 読めない：{u}')
    for d0 in j['deals']:
        d=clean(d0,ids,x)
        if d is None: continue
        if isinstance(d,str): hold.append(f"{x} {name[ids[0]]} {d}：{d0.get('item')} {d0.get('price')}円"); continue
        # もう入っている店は外す（同じ値段・重なる期間・似た名前）
        d['stores']=[s for s in d['stores'] if not any(s in o['stores'] and same(d,o) for o in old+new)]
        if not d['stores']: continue
        # 同じチェーンの別の店で同じ特売なら、1行にまとめる
        t=next((o for o in new if chain(o['stores'][0])==chain(d['stores'][0]) and (o['from'],o['to'],o['g'])==(d['from'],d['to'],d['g']) and same(d,o) and sim(o['item'],d['item'])>.6),None)
        if t: t['stores']+=d['stores']
        else: new.append(d)
KEY='cat stores item size price tax g from to note kind per'.split()
def out(d):
    o={k:(int(v) if isinstance(v,float) and v==int(v) else v) for k in KEY if (v:=d.get(k)) not in(None,'')}; o['by']='gemini'; return json.dumps(o,ensure_ascii=False)
EV=re.compile(r'割引|OFF|％|%|\d倍|均一|半額|クーポン|ポイント.*倍'); ev=[json.loads(l) for l in (R/'data/events.jsonl').read_text().splitlines() if l.strip()]; ne=[]
SKIP=re.compile(r'ケーキ|ギフト|お歳暮|お年賀|ボーナスポイント|宅配|ペット|化粧|スキン|ニベア|洗剤|おむつ|ビール|予告|予約')
ptx=lambda t:re.findall(r'(\d+)倍',t)
for x in done:
    for e in J[x].get('events') or []:
        t=re.sub(r'\s+',' ',str(e.get('text',''))).strip()
        try: ok=EV.search(t) and not SKIP.search(t) and len(t)<=70 and not('jm-hatogaya' in where[x] and '豚' in t) and D(e['from'])<=D(e['to']) and D(e['to'])>=D(DAY.name)
        except (KeyError,ValueError,TypeError): ok=False
        if not ok: continue
        n=dict(stores=where[x],text=t,**{'from':e['from'],'to':e['to']})
        if any(set(o['stores'])&set(n['stores']) and o.get('from',n['from'])<=n['to'] and n['from']<=o.get('to',n['to']) and (sim(o['text'],t)>.5 or (ptx(t) and ptx(t)==ptx(o['text']) and 'ポイント' in o['text'])) for o in ev+ne): continue
        ne.append(n)
with open(R/'data/deals.jsonl','a') as f: f.writelines(out(d)+'\n' for d in new)
with open(R/'data/events.jsonl','a') as f: f.writelines(json.dumps(dict(e,by='gemini'),ensure_ascii=False)+'\n' for e in ne)
p=R/'data/read.json'; r=json.loads(p.read_text()); [r.setdefault(x,DAY.name) for x in done]; p.write_text(json.dumps(r,indent=0))
(DAY/'保留.txt').write_text('\n'.join(hold)+'\n')
ng=[x for x in J if x not in done]
print(f'足した特売{len(new)}件・催し{len(ne)}件　保留{len(hold)}件　読めなかった画像{len(ng)}枚')
