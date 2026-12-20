#!/usr/bin/env python3
"""data/ の特売データを検査して index.html と data/価格履歴.md を作る。  python3 -I tools/build.py
1つでもおかしければ何も書かずに止まる。"""
import json,re,sys,datetime,collections
from pathlib import Path
R=Path(__file__).resolve().parent.parent
D=datetime.date.fromisoformat
CFG=json.loads((R/'data/criteria.json').read_text()); CATS=CFG['cats']
stores=json.loads((R/'tools/stores.json').read_text()); SID={s['id']:s['name'] for s in stores}
def lines(p):
    for n,l in enumerate((R/p).read_text().splitlines(),1):
        if l.strip():
            try: yield n,json.loads(l)
            except ValueError as e: sys.exit(f'NG {p} {n}行目が読めない：{e}')
ng=[]; seen={}; deals=[]; events=[]
for n,d in lines('data/deals.jsonl'):
    def bad(m): ng.append(f"deals {n}行目 {d.get('item')}：{m}")
    miss=[k for k in('cat','stores','item','size','price','tax','from','to') if k not in d]
    if miss: bad(f'項目が足りない {miss}'); continue
    if d['cat'] not in CATS: bad('cat が無い '+d['cat']); continue
    for s in d['stores']:
        if s not in SID: bad('店の名前が違う '+s)
    # ジャパンミートの豚肉（精肉）は載せない決まり
    if 'jm-hatogaya' in d['stores'] and (d['cat'].startswith('pork') or ('豚' in d['item'] and d['cat']!='processed')): bad('ジャパンミート鳩ヶ谷店の豚肉は載せない')
    if abs(d['tax']-d['price']*1.08)>=1.01: bad(f"税込が合わない 税抜{d['price']} 税込{d['tax']}")
    if not D(d['from'])<=D(d['to']): bad('期間が逆')
    if (D(d['to'])-D(d['from'])).days>45: bad('期間が長すぎる')
    if CATS[d['cat']].get('per')=='100g' and not d.get('g') and not d.get('per'): bad('重さ g（か1切あたりの per）が無い')
    if d['cat']=='other' and not d.get('kind'): bad('kind（飲料・調味料など）が無い')
    for s in d['stores']:
        k=(s,d['cat'],d['item'],d['price'],d['from'],d['to'])
        if k in seen: bad(f'{seen[k]}行目と重複')
        seen[k]=n
    if d.get('g'): d['unit']=round(d['price']/d['g']*100,1); d['unitTax']=round(d['tax']/d['g']*100,1)
    elif d.get('kind') in('魚介','野菜') and (m:=re.match(r'(\d+)g(?!×)',d['size'])):   # 魚介・野菜も100g当りで比べられるようにする（判定は付けない）
        d['unit']=round(d['price']/int(m[1])*100,1); d['unitTax']=round(d['tax']/int(m[1])*100,1)
    if 'unit' not in d and (d['cat'].startswith(('fish','chicken')) or d.get('kind')=='魚介') and (m:=re.search(r'(\d+)(切|枚|尾|本)',d['size']) or re.search(r'(\d+)(切|枚|尾|本)',d['item'])):
        d['pcs']=m[2]; d['pcTax']=round(d['tax']/int(m[1]),1)                         # 1切あたりの税込（読み取りの per は税込と税抜が混ざるので使わない）
    c=CATS[d['cat']]; v=d.get('unit',d['price'])
    if c.get('hot') and not(CATS[d['cat']].get('per')=='100g' and not d.get('g')): d['level']=2 if v<=c['super'] else 1 if v<=c['hot'] else 0
    else: d['level']=0
    deals.append(d)
for n,e in lines('data/events.jsonl'):
    if not all(s in SID for s in e['stores']): ng.append(f'events {n}行目 店の名前が違う')
    if not('from' in e or 'weekly' in e or 'monthly' in e): ng.append(f'events {n}行目 日付が無い')
    if 'jm-hatogaya' in e['stores'] and '豚' in e['text']: ng.append(f'events {n}行目 ジャパンミート鳩ヶ谷店の豚肉は載せない')
    events.append(e)
if ng: sys.exit('NG\n'+'\n'.join(ng))
cov=json.loads((R/'data/coverage.json').read_text()); last=D(cov['checked'][:10])
KEEP=str(last-datetime.timedelta(1))   # ページに入れるのは終わっていない物だけ（過去分は data/ に残る）
data=dict(checked=cov['checked'],cats=CATS,stores=stores and [dict(id=s['id'],name=s['name'],group=s['group']) for s in stores],coverage=cov['stores'],
  deals=[d for d in deals if d['to']>=KEEP],events=[e for e in events if e.get('to','9999')>=KEEP])
js=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
html=(R/'tools/template.html').read_text(); assert html.count('/*DATA*/null')==1
(R/'index.html').write_text(html.replace('/*DATA*/null',js))
LV=['','🔥激アツ','🔥🔥超特大']; out=['# 川口市 特売価格の履歴','',f'確認日時 {cov["checked"]}　全{len(deals)}件（`data/deals.jsonl` から自動で作成。手で書き換えない）']
for c,v in CATS.items():
    rows=sorted([d for d in deals if d['cat']==c],key=lambda d:(d['from'],d.get('unit',d['price'])),reverse=True)
    if not rows: continue
    out+=['',f"## {v['name']}"+(f"（🔥 税抜{v['hot']:,}円以下・🔥🔥 {v['super']:,}円以下）" if v.get('hot') else ''),'','| 期間 | 店舗 | 商品 | 容量 | 税抜 | 税込 | 100g当り税抜 | 判定 |','|---|---|---|---|---:|---:|---:|---|']
    out+=[f"| {d['from']}〜{d['to'][5:]} | {'・'.join(SID[s] for s in d['stores'])} | {d['item']}{'（前回の記録・未確認）' if d.get('unverified') else ''} | {d['size']} | {d['price']:,} | {d['tax']:,} | {d.get('unit','')} | {LV[d['level']]} |" for d in rows]
(R/'data/価格履歴.md').write_text('\n'.join(out)+'\n')
c=collections.Counter(d['level'] for d in deals)
print(f"OK 特売{len(deals)}件（ページに{len(data['deals'])}件）・催し{len(events)}件　🔥{c[1]} 🔥🔥{c[2]}　index.html {len(html)+len(js):,}字")
