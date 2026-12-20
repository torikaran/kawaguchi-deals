#!/usr/bin/env python3
"""対象店のチラシ一覧と画像を集める。 python3 -I tools/fetch.py
出るもの: cache/<今日>/index.json（店ごとのチラシ・期間・画像）、cache/img/（画像。同じURLは取り直さない）
取得を断っているサイト（トクバイ・業務スーパー公式・セイムス公式など）には行かない。"""
import json,re,subprocess,hashlib,datetime,html,time,pathlib,urllib.parse,threading,tempfile,os
from concurrent.futures import ThreadPoolExecutor
ROOT=pathlib.Path(__file__).resolve().parent.parent
JST=datetime.timezone(datetime.timedelta(hours=9)); NOW=datetime.datetime.now(JST); TODAY=NOW.date()
LAST=TODAY+datetime.timedelta(days=2)
IMG=ROOT/'cache/img'; IMG.mkdir(parents=True,exist_ok=True)
DAY=ROOT/'cache'/TODAY.isoformat(); DAY.mkdir(exist_ok=True)

LOCK={}; GUARD=threading.Lock()
def get(url,out=None):
    """同じサイトへは1件ずつ間をあけて取る（別のサイトどうしは同時に進む）"""
    h=urllib.parse.urlsplit(url).netloc
    with GUARD: lk=LOCK.setdefault(h,threading.Lock())
    tmp=tempfile.mktemp(dir=DAY)
    with lk:
        time.sleep(0.25)
        r=subprocess.run(['curl','-sL','-g','-m','40','--retry','2','-w','%{http_code}','-o',tmp,url],capture_output=True,text=True)
    try:
        if r.stdout!='200': raise RuntimeError(f'HTTP {r.stdout} {url}')
        if out: os.replace(tmp,out); return None
        return open(tmp,errors='ignore').read()
    finally:
        if os.path.exists(tmp): os.remove(tmp)
def utc(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(JST)
def title_dates(t):
    """「12月19日(土)～12月21日(月)号」「12/21～22」→ 日付2つ"""
    m=re.findall(r'(\d{1,2})[月/](\d{1,2})',t); ds=[]
    for a,b in m[:2]:
        try: d=datetime.date(TODAY.year,int(a),int(b))
        except ValueError: continue
        if (TODAY-d).days>200: d=d.replace(year=d.year+1)
        if (d-TODAY).days>200: d=d.replace(year=d.year-1)
        ds.append(d)
    return ds

def delish(key):
    t=get(f'https://chirashi.delishkitchen.tv/shops/{key}')
    d=json.loads(re.search(r'<script[^>]*__NUXT_DATA__[^>]*>(.*?)</script>',t,re.S).group(1))
    def r(i,n=0):
        if not isinstance(i,int) or i<0 or n>16: return None
        v=d[i]
        if isinstance(v,dict): return {k:r(x,n+1) for k,x in v.items()}
        if isinstance(v,list):
            if v and isinstance(v[0],str) and v[0] in('Reactive','ShallowReactive','Ref','Set'): return r(v[1],n+1) if len(v)>1 else None
            return [r(x,n+1) for x in v]
        return v
    out={}
    for f in r(0)['pinia']['chirashi']['chirashi']['flyers']:
        k=(f['start_date'],f['end_date'],f['title'],(f['shufoo'] or {}).get('content_id') or f['title'])
        out.setdefault(k,[]).append(f['large_image_url'])
    return [dict(title=k[2],start=utc(k[0]).isoformat(),end=utc(k[1]).isoformat(),images=v) for k,v in out.items()]
def shufoo(key):
    if key.startswith('?'):
        t=get('https://www.shufoo.net/pntweb/shopNameSearchList/?keyword='+urllib.parse.quote(key[1:]))
        m=re.search(r'shopDetail/(\d+)/',t[t.find('検索結果'):]) ; hits=re.findall(r'shopDetail/(\d+)/[^>]*>\s*([^<]*鳩[ヶケ]谷[^<]*)',t)
        if not hits: raise RuntimeError('シュフーに店が見つからない')
        print('   シュフーの候補',hits[:4]); key=hits[0][0]
    t=get(f'https://www.shufoo.net/pntweb/shopDetail/{key}/'); out=[]
    for li in re.findall(r'<li class="shop_chirashi_list_item.*?</li>',t,re.S):
        ti=html.unescape(re.search(r'title="([^"]*)"',li).group(1)); m=re.search(r'//(ipqcache2\.shufoo\.net/c/[^"]+?/index/img)/thumb',li)
        if m: out.append(dict(title=ti,start=None,end=None,images=[f'https://{m.group(1)}/mobile/image{n}.webp' for n in (1,2,3,4)],guess=True))
    return out
def yaoko(key):
    out=[]
    for f in json.loads(get(f'https://yap-pd.yaoko-net.com/api/flyers?shop_code={key}'))['data']['flyers']:
        d=json.loads(get(f"https://yap-pd.yaoko-net.com/api/flyer?shop_code={key}&flyer_id={f['flyer_id']}"))['data']
        out.append(dict(title=f['title'],start=utc(f['datetime_start']).isoformat(),end=utc(f['datetime_end']).isoformat(),
            images=['https://yap-pd.yaoko-net.com/'+d[k] for k in sorted(d) if re.fullmatch(r'image\d*',k) and d[k]]))
    return out
def aeon(key):
    B='https://chirashi.otoku.aeonsquare.net/viewer/'
    return [dict(title=f['title'],start=f['start'],end=f['end'],images=[B+'images/'+i for i in f['images']]) for f in json.loads(get(f'{B}json/{key}.json'))['fliers'].values()]
def ok(key):
    t=get('https://ok-corporation.jp/flyer/'); m=re.search(r'【'+key+r'】商品情報紙([^<]*)</h3>(.*?)(?=【関西】商品情報紙|$)',t,re.S)
    return [dict(title='商品情報紙'+m.group(1),start=None,end=None,images=re.findall(r'data-src="(https://ok-corporation.jp/archives/[^"]+\.jpg)"',m.group(2)))]
def comodi(key):
    if key.startswith('?'):
        t=get('https://www.comodi-iida.co.jp/store/saitama/'); m=re.search(r'store/saitama/(s\d+)/">\s*'+key[1:],t)
        if not m: raise RuntimeError('公式の埼玉の店舗一覧に店名が無い')
        key=m.group(1)
    t=get(f'https://www.comodi-iida.co.jp/store/saitama/{key}/'); out={}
    for b in re.split(r'<div class="flyer-item">',t)[1:]:
        for x in re.finditer(r'data-flyer="([^"]+)"(?:\s+data-flyer-back="([^"]*)")?.*?<p class="flyer-period">([^<]*)</p>',b,re.S):
            out.setdefault((x.group(1),x.group(3)),dict(title=x.group(3),start=None,end=None,images=[u for u in x.group(1,2) if u]))
    return list(out.values())
SRC=dict(delish=delish,shufoo=shufoo,yaoko=yaoko,aeon=aeon,ok=ok,comodi=comodi)
NOISE=re.compile(r'年末年始営業|営業時間|当選|予約|募集|アーカイブ|ヘアカラー|お寿司はTOP')

def one(s):
    e=dict(id=s['id'],name=s['name'],group=s['group'],flyers=[],error=s.get('reason')); log=[]
    if not s['src']: return e,'× '+s['name']+' '+s['reason']
    try: fl=SRC[s['src']](s['key'])
    except Exception as x: e['error']=f'取得に失敗（{x}）'; return e,f"！ {s['name']} {x}"
    for f in fl:
        ds=title_dates(f['title'])
        a=datetime.date.fromisoformat(f['start'][:10]) if f['start'] else (ds[0] if ds else None)
        b=datetime.date.fromisoformat(f['end'][:10]) if f['end'] else (ds[1] if len(ds)>1 else None)
        if (b and b<TODAY) or (a and a>LAST): continue
        f['from'],f['to']=str(a) if a else None,str(b or (a+datetime.timedelta(6) if a and s['src']=='ok' else a) or '') or None
        f['keep']=not NOISE.search(f['title']); f['files']=[]
        # main＝値段を読むチラシ（短い期間のもの・食品やクーポンのもの）
        f['main']=f['keep'] and bool((a and b and (b-a).days<=8 and s['group']=='super') or MAIN.search(f['title']))
        for u in f['images'] if f['keep'] else []:
            p=IMG/(hashlib.md5(u.encode()).hexdigest()[:10]+re.search(r'\.(webp|jpg|jpeg|png)',u.split('?')[0]).group(0))
            if not p.exists():
                try: get(u,p)
                except RuntimeError as x:
                    if f.get('guess'): break
                    log.append(f'   ！{x}'); continue
            f['files'].append(p.name)
        e['flyers'].append(f)
    if not any(f['main'] for f in e['flyers']): e['error']='今日〜明後日に有効な、値段の載ったチラシの掲載が無い'
    log.insert(0,('○ ' if not e['error'] else '－ ')+s['name']+' | '+' / '.join(f"{f['title'][:26]}({len(f['files'])})" for f in e['flyers'] if f['main']))
    return e,'\n'.join(log)
MAIN=re.compile(r'お買得情報|100品|家計応援祭|商品情報紙|チラシ掲載中|チラシのご案内|ピックアップ|特売|週目|【食品】|【冷凍食品|クーポン【表紙】|15％OFF|^12/16号|お客さま感謝デー|大感謝祭|ポイント大還元')
stores=json.loads((ROOT/'tools/stores.json').read_text())
with ThreadPoolExecutor(8) as ex: res=list(ex.map(one,stores))
index=[e for e,_ in res]
for _,l in res: print(l)
(DAY/'index.json').write_text(json.dumps(index,ensure_ascii=False,indent=1))
# 店ごとの「どの日のチラシまで出ているか」（公開ページの「確認できなかった店」に使う）
(ROOT/'data/coverage.json').write_text(json.dumps(dict(checked=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M'),
  stores=[dict(id=e['id'],name=e['name'],group=e['group'],error=e['error'],spans=sorted({(f['from'] or '',f['to'] or f['from'] or '') for f in e['flyers'] if f['main']})) for e in index]),ensure_ascii=False,indent=1))
m={x for e in index for f in e['flyers'] if f['main'] for x in f['files']}
(DAY/'main.txt').write_text('\n'.join(sorted(m)))
done=json.loads((ROOT/'data/read.json').read_text()) if (ROOT/'data/read.json').exists() else {}
new=sorted(m-set(done)); (DAY/'new.txt').write_text('\n'.join(new))
where={x:e['name']+' '+f['title'] for e in index for f in e['flyers'] for x in f['files']}
print('値段を読む画像',len(m),'枚　うち新しい画像',len(new),'枚')
for x in new: print('  ',x,where[x])
