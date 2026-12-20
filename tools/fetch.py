#!/usr/bin/env python3
"""対象店のチラシ一覧と画像を集める。 python3 -I tools/fetch.py
店の追加.txt に書いた店だけを試す時は python3 -I tools/fetch.py --check （記録は書き換えない）
出るもの: cache/<今日>/index.json（店ごとのチラシ・期間・画像）、cache/img/（画像。同じURLは取り直さない）
取得を断っているサイト（トクバイ・業務スーパー公式・セイムス公式など）には行かない。どの店も allowed() で robots.txt を見る。"""
import json,re,sys,subprocess,hashlib,datetime,html,time,pathlib,urllib.parse,urllib.robotparser,threading,tempfile,os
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
# ---- 店の追加.txt で足した店 ----
ROBOT={}
def allowed(url):
    """サイトの決まり（robots.txt）で、一般の自動取得かClaudeの取得が断られていれば False"""
    u=urllib.parse.urlsplit(url); k=f'{u.scheme}://{u.netloc}'
    if k not in ROBOT:
        rp=urllib.robotparser.RobotFileParser()
        try: t=get(k+'/robots.txt')
        except RuntimeError: t=''                      # 決まりのファイルが無いサイト
        rp.parse([] if t.lstrip()[:1]=='<' else t.splitlines()); ROBOT[k]=rp
    return all(ROBOT[k].can_fetch(a,url) for a in('*','ClaudeBot','Claude-User','Claude-Web','anthropic-ai'))
class Refused(Exception): pass
def size(p):
    r=subprocess.run(['sips','-g','pixelWidth','-g','pixelHeight',str(p)],capture_output=True,text=True).stdout; m=re.findall(r'pixel\w+: (\d+)',r)
    return tuple(map(int,m)) if len(m)==2 else (0,0)
def page(url):
    """どのサイトでも：ページの中から、チラシらしい大きな画像を探す"""
    if not allowed(url): raise Refused
    t=get(url); ti=html.unescape((re.findall(r'<title[^>]*>([^<]*)',t) or [''])[0]).strip(); c=[]
    for m in re.finditer(r'["\'(]([^"\'()\s<>]+?\.(?:jpe?g|png|webp)(?:\?[^"\'()\s<>]*)?)["\')]',t,re.I):
        u=urllib.parse.urljoin(url,html.unescape(m[1]).replace('\\/','/')); near=t[max(0,m.start()-200):m.end()+200]
        if u not in [x for _,x in c]: c.append((0 if re.search(r'チラシ|ちらし|flyer|chirashi|tirashi|leaflet|tokubai',m[1]+near,re.I) else 1,u))
    big=[]; no=0
    for k,u in sorted(c,key=lambda x:x[0])[:30]:
        if not allowed(u): no+=k==0; continue
        p=IMG/(hashlib.md5(u.encode()).hexdigest()[:10]+re.search(r'\.(webp|jpg|jpeg|png)',u.split('?')[0],re.I).group(0))
        try: p.exists() or get(u,p)
        except RuntimeError: continue
        w,h=size(p)
        if min(w,h)>=700 and max(w,h)>=1000 and max(w,h)/min(w,h)<=2.2: big.append((k,u))
        elif p.exists(): p.unlink()
    if any(k==0 for k,_ in big): big=[x for x in big if x[0]==0]     # 「チラシ」と書いてある画像があれば、それだけにする
    if not big and no: raise RuntimeError('チラシの画像の置き場所が、自動取得を断っている')
    if not big: raise RuntimeError('このページに、チラシの画像が見つからない'+('（PDFのチラシにはまだ対応していない）' if re.search(r'\.pdf',t,re.I) else ''))
    return [dict(title='チラシのご案内 '+ti[:40],start=None,end=None,images=[u for _,u in big[:8]])]
def added():
    """店の追加.txt を読み、tools/stores.json に合わせる"""
    P=ROOT/'tools/stores.json'; S=json.loads(P.read_text()); before=json.dumps(S); T=ROOT/'店の追加.txt'; want={}
    for n,l in enumerate(T.read_text().splitlines() if T.exists() else [],1):
        l=l.strip().replace('｜','|')
        if not l or l[0] in '#＃': continue
        v=[x.strip() for x in l.split('|')]
        if len(v)<2 or not v[0] or not re.match(r'https?://[^/\s]+',v[1]): print(f'！ 店の追加.txt {n}行目：「店の名前 | URL」の形になっていない：{l}'); continue
        if m:=re.search(r'chirashi\.delishkitchen\.tv/shops/([\w-]{20,})',v[1]): s=('delish',m[1])
        elif m:=re.search(r'shufoo\.net/pntweb/shopDetail/(\d+)',v[1]): s=('shufoo',m[1])
        else: s=('page',v[1])
        want[re.sub(r'\s+',' ',v[0])]=(*s,v[1],'drug' if 'ドラッグ' in ''.join(v[2:]) else 'super')
    for s in S:
        w=want.pop(s['name'],None)
        if w:                                                     # 前からある店（確認不可だった店など）のURLを足した・変えた
            if 'was' not in s and not s.get('added'): s['was']={k:s.get(k) for k in('src','key','reason')}
            s.update(src=w[0],key=w[1],url=w[2],off=False)
        elif s.get('was'): s.update(s.pop('was')); s.pop('url',None); s.pop('off',None)
        elif s.get('added'): s['off']=True                        # 行を消した店。過去の記録のため、名前だけ残す
    for n,(a,b,u,g) in want.items(): S.append(dict(id='add-'+hashlib.md5(n.encode()).hexdigest()[:8],name=n,group=g,src=a,key=b,url=u,added=True,off=False))
    if json.dumps(S)!=before: P.write_text('[\n'+',\n'.join(' '+json.dumps(s,ensure_ascii=False,separators=(',',':')) for s in S)+'\n]\n')
    return [s for s in S if not s.get('off')]
SRC=dict(page=page,delish=delish,shufoo=shufoo,yaoko=yaoko,aeon=aeon,ok=ok,comodi=comodi)
NOISE=re.compile(r'年末年始営業|営業時間|当選|予約|募集|アーカイブ|ヘアカラー|お寿司はTOP')

def one(s):
    e=dict(id=s['id'],name=s['name'],group=s['group'],flyers=[],error=s.get('reason')); log=[]
    if s.get('url') and not allowed(s['url']): e['error']='サイトがAIの自動取得を断っているため'; return e,f"× {s['name']} {e['error']}（{s['url']}）"
    if not s['src']: return e,'× '+s['name']+' '+s['reason']
    try: fl=SRC[s['src']](s['key'])
    except Exception as x: e['error']=f'取得に失敗（{re.sub(chr(32)+"https?://.*","",str(x))}）'; return e,f"！ {s['name']} {x}"
    for f in fl:
        ds=title_dates(f['title'])
        a=datetime.date.fromisoformat(f['start'][:10]) if f['start'] else (ds[0] if ds else None)
        b=datetime.date.fromisoformat(f['end'][:10]) if f['end'] else (ds[1] if len(ds)>1 else None)
        if (b and b<TODAY) or (a and a>LAST): continue
        f['from'],f['to']=str(a) if a else None,str(b or (a+datetime.timedelta(6) if a and s['src']=='ok' else a) or '') or None
        f['keep']=not NOISE.search(f['title']); f['files']=[]
        # main＝値段を読むチラシ（短い期間のもの・食品やクーポンのもの）
        f['main']=f['keep'] and bool((s.get('url') and s['group']=='super' and not(a and b and (b-a).days>14)) or (a and b and (b-a).days<=8 and s['group']=='super') or MAIN.search(f['title']))
        for u in f['images'] if f['keep'] else []:
            if not allowed(u): e['error']='チラシの画像の置き場所が、自動取得を断っているため'; continue     # どの店も同じ決まりで見る（2026-12-21）
            p=IMG/(hashlib.md5(u.encode()).hexdigest()[:10]+re.search(r'\.(webp|jpg|jpeg|png)',u.split('?')[0],re.I).group(0))
            if not p.exists():
                try: get(u,p)
                except RuntimeError as x:
                    if f.get('guess'): break
                    log.append(f'   ！{x}'); continue
            f['files'].append(p.name)
        e['flyers'].append(f)
    if e['error']: e['flyers']=[]; return e,f"× {s['name']} {e['error']}"
    if not any(f['main'] for f in e['flyers']): e['error']='今日〜明後日に有効な、値段の載ったチラシの掲載が無い'
    log.insert(0,('○ ' if not e['error'] else '－ ')+s['name']+' | '+' / '.join(f"{f['title'][:26]}({len(f['files'])})" for f in e['flyers'] if f['main']))
    return e,'\n'.join(log)
MAIN=re.compile(r'お買得情報|100品|家計応援祭|商品情報紙|チラシ掲載中|チラシのご案内|ピックアップ|特売|週目|【食品】|【冷凍食品|クーポン【表紙】|15％OFF|^12/16号|お客さま感謝デー|大感謝祭|ポイント大還元')
stores=added(); CHECK='--check' in sys.argv
if CHECK:
    stores=[s for s in stores if s.get('url')]
    if not stores: sys.exit('店の追加.txt に、まだ店が書かれていない')
with ThreadPoolExecutor(8) as ex: res=list(ex.map(one,stores))
index=[e for e,_ in res]
for _,l in res: print(l)
if CHECK: sys.exit(0)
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
