# Uch holat: 1) hammasi ishlaydi; 2) cbu.uz ishlamaydi; 3) cbu.uz, banklar va mis ishlamaydi (yumshoq)
import sys,os,json,datetime as dt,subprocess
sys.path.insert(0,"kurs_bot"); import kurs
eski=json.load(open(kurs.HOLAT)); bugun=dt.datetime.now(kurs.TZ).date(); asl=kurs.ol
def toxta(*k):
    def f(url,**a): return None if any(x in url for x in k) else asl(url,**a)
    return f
for nom,k,y in (("ODATIY",(),False),("CBU YOQ",("cbu.uz",),False),("CBU+BANK+MIS YOQ",("cbu.uz","bank.uz","HG"),True)):
    kurs.ol=toxta(*k)
    try:
        d,m,n=kurs.yigish(bugun,eski,yumshoq=y)
        print("NATIJA",nom,"| usd",d["usd"],"|",m.replace("\n"," / "),"|",json.dumps(n))
        i=nom.replace(" ","_").replace("+","_"); json.dump(d,open(i+".json","w"),ensure_ascii=False); subprocess.run([sys.executable,"kurs_bot/shablon.py",i+".json",f"sinov/{i}.png"],check=True)
    except Exception as e: print("NATIJA",nom,"XATO",repr(e))
