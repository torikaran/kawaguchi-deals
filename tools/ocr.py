#!/usr/bin/env python3
"""チラシ画像を文字にする（Mac内蔵のVision。4つ並行、済んだ画像は飛ばす）
uv run --python 3.12 --with pyobjc-framework-Vision --with pyobjc-framework-Quartz python tools/ocr.py [画像名…]
出るもの: cache/txt/<画像名>.txt  1行＝ x y 高さ 文字（千分率、左上が0）"""
import sys,pathlib,datetime
from concurrent.futures import ProcessPoolExecutor,as_completed
ROOT=pathlib.Path(__file__).resolve().parent.parent; TXT=ROOT/'cache/txt'
def run(name):
    import Vision,Quartz,objc
    from Foundation import NSURL
    with objc.autorelease_pool():
        src=Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(str(ROOT/'cache/img'/name)),None)
        img=src and Quartz.CGImageSourceCreateImageAtIndex(src,0,None)
        if not img: return name,-1
        W,H=Quartz.CGImageGetWidth(img),Quartz.CGImageGetHeight(img); n=3 if max(W,H)>2000 else 2; L=[]
        for j in range(n):           # 小さい字を落とさないよう、重ねながら分けて読む
            for i in range(n):
                w,h=W//n,H//n; x0,y0=max(0,i*w-w//10),max(0,j*h-h//10); x1,y1=min(W,(i+1)*w+w//10),min(H,(j+1)*h+h//10)
                c=Quartz.CGImageCreateWithImageInRect(img,Quartz.CGRectMake(x0,y0,x1-x0,y1-y0))
                r=Vision.VNRecognizeTextRequest.alloc().init(); r.setRecognitionLevel_(0); r.setRecognitionLanguages_(['ja-JP','en-US']); r.setUsesLanguageCorrection_(False)
                Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(c,{}).performRequests_error_([r],None)
                for o in r.results() or []:
                    t=o.topCandidates_(1)[0].string(); b=o.boundingBox()
                    X=int((x0+b.origin.x*(x1-x0))*1000/W); Y=int((y0+(1-b.origin.y-b.size.height)*(y1-y0))*1000/H); hh=int(b.size.height*(y1-y0)*1000/H)
                    if not any(abs(a-X)<8 and abs(q-Y)<8 and t in s for a,q,_,s in L): L.append((X,Y,hh,t))
        L.sort(key=lambda a:(a[1],a[0])); (TXT/(name+'.txt')).write_text('\n'.join(f'{a} {b} {c} {d}' for a,b,c,d in L))
        return name,len(L)
if __name__=='__main__':
    TXT.mkdir(parents=True,exist_ok=True)
    today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    names=sys.argv[1:] or (ROOT/'cache'/today/'main.txt').read_text().split()
    todo=[n for n in names if not (TXT/(n+'.txt')).exists()]
    with ProcessPoolExecutor(4) as ex:
        for f in as_completed([ex.submit(run,n) for n in todo]): print(*f.result(),flush=True)
    print('読み取り',len(todo),'枚／済み',len(names)-len(todo),'枚')
