"""Kurs botini buzilgan javoblar bilan sinash. Kanalga hech narsa yuborilmaydi."""
import datetime as dt, json, os, subprocess, sys, tempfile, traceback
sys.path.insert(0, "kurs_bot")
import kurs
kurs.time.sleep = lambda s: None
bugun = dt.datetime.now(kurs.TZ).date()
old = json.load(open("kurs_bot/holat.json"))
asl = kurs.ol

print("##### 1. Yahoo javobi aslida qanday")
for b in ("GC=F", "SI=F", "BZ=F", "HG=F"):
    t = asl(f"https://query1.finance.yahoo.com/v8/finance/chart/{b}?range=5d&interval=1d")
    try:
        r = json.loads(t)["chart"]["result"][0]; m = r["meta"]
        print(b, {k: m.get(k) for k in ("regularMarketPrice", "regularMarketTime", "regularMarketChangePercent", "chartPreviousClose", "previousClose")},
              "timestamp:", r.get("timestamp"), "indicators:", json.dumps(r.get("indicators"))[:400])
    except Exception as e:
        print(b, type(e).__name__, e, str(t)[:300])

kesh = {}
def yigib(url, *a, **k):
    if url not in kesh:
        kesh[url] = asl(url, *a, **k)
    return kesh[url]

def sina(nom, yumshoq):
    try:
        d, m, n = kurs.yigish(bugun, old, yumshoq=yumshoq)
        json.dump(d, open("d.json", "w"), ensure_ascii=False)
        p = subprocess.run([sys.executable, "kurs_bot/shablon.py", "d.json", f"sinov/{nom}.png"], capture_output=True, text=True)
        return "OK" if p.returncode == 0 else "RASM XATO " + p.stderr[-300:], d, m
    except Exception as e:
        return f"XATO {type(e).__name__}: {e}", None, None

jim = lambda *a: None
print("\n##### 2. Haqiqiy manbalar bilan")
kurs.ol = yigib
for y in (False, True):
    r, d, m = sina(f"haqiqiy_{y}", y); print(f"yumshoq={y}:", r); print(m)
    if d: print([(b["nom"], b["narx"], b["foiz"]) for b in d["bozor"]], d["bozor_sana"])

print("\n##### 3. Buzilgan javoblar")
log = kurs.log; kurs.log = jim
urls = list(kesh)
YOMON = {"javob yo'q": None, "bo'sh": "", "{}": "{}", "[]": "[]", "null": "null", "html": "<html><body>Blocked</body></html>",
         "close yo'q": '{"chart":{"result":[{"meta":{"regularMarketPrice":1},"indicators":{"quote":[{}]}}]}}',
         "result null": '{"chart":{"result":null,"error":{"code":"x"}}}', "yarim json": '{"chart":{"resu'}
yiqildi = jami = 0
def tekshir(nom, buzuq, y=True):
    global yiqildi, jami
    def f(url, *a, **k):
        v = buzuq(url)
        return v if v != "ASL" else yigib(url, *a, **k)
    kurs.ol = f
    r, d, m = sina("buzuq", y); jami += 1
    if r != "OK":
        yiqildi += 1
    return r
for u in urls:
    for ynom, y in YOMON.items():
        r = tekshir(u, lambda url: y if url == u else "ASL")
        if r != "OK": print("YIQILDI", u[:80], "|", ynom, "|", r)
print("bitta manba buzilgan holatlar:", jami, "yiqilgani:", yiqildi)
for ynom, y in YOMON.items():
    print("hamma Yahoo buzuq,", ynom, "| qat'iy:", tekshir("", lambda url: y if "yahoo" in url else "ASL", False), "| yumshoq:", tekshir("", lambda url: y if "yahoo" in url else "ASL"))
    print("faqat cbu.uz ishlaydi,", ynom, ":", tekshir("", lambda url: "ASL" if "cbu.uz" in url else y))
    print("cbu.uz va jahon bozori buzuq,", ynom, ":", tekshir("", lambda url: "ASL" if any(s in url for s in ("bank.uz", "qulaykurs", "goldenpages")) else y))
    print("hammasi buzuq (to'xtashi kerak),", ynom, ":", tekshir("", lambda url: y))
kurs.log = log

print("\n##### 4. Jadval ishlatadigan yo'lning o'zi: main() kanal rejimida, kanal o'rniga Gafurning o'ziga")
kurs.ol = asl
if os.environ.get("KURS_BOT_TOKEN"):
    h = tempfile.mktemp(); json.dump(old, open(h, "w")); kurs.HOLAT = h
    asl_tg = kurs.tg
    def tg(metod, mayd, fayl=None):
        mayd = dict(mayd); assert mayd["chat_id"] == os.environ["ADMIN_CHAT"]
        for k in ("caption", "text"):
            if k in mayd: mayd[k] = "SINOV, kanalga chiqmadi\n\n" + mayd[k]
        return asl_tg(metod, mayd, fayl)
    kurs.tg = tg
    os.environ["KANAL"] = os.environ["ADMIN_CHAT"]
    sys.argv = ["kurs.py", "kanal"]
    kurs.main()
    print("holat:", open(h).read())
    kurs.main()          # ikkinchi marta: qayta yubormasligi kerak
