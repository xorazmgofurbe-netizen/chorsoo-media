"""
Chorsoo 07:00 kurs posti.

Har kuni GitHub Actions ishga tushiradi (kompyuter o'chiq bo'lsa ham):
  1) narxlarni bir nechta manbadan yig'adi va solishtiradi;
  2) kelishilgan dizayndagi rasmni chizadi (shablon.py);
  3) 07:00 da (Toshkent) kurs boti orqali kanalga yuboradi.

Ishga tushirish:
  python3 kurs_bot/kurs.py quruq   -> faqat rasm va matn (hech narsa yuborilmaydi)
  python3 kurs_bot/kurs.py sinov   -> rasm va matn ADMIN_CHAT ga (kanalga emas)
  python3 kurs_bot/kurs.py kanal   -> 07:00 ni kutib, kanalga yuboradi

Muhit o'zgaruvchilari (GitHub Secrets):
  KURS_BOT_TOKEN  - "Chorsoo kurs" botining tokeni (BotFather)
  KANAL           - kanal, masalan @Chorsoo
  ADMIN_CHAT      - Gafurning Telegram ID'si (sinov va xato xabarlari uchun)
"""
import datetime as dt, html, json, os, re, statistics, subprocess, sys, time, urllib.request

PAPKA = os.path.dirname(os.path.abspath(__file__))
HOLAT = os.path.join(PAPKA, "holat.json")          # oxirgi yuborilgan kun va narxlar
TZ = dt.timezone(dt.timedelta(hours=5))            # Toshkent, yozgi vaqt yo'q
UNSIYA = 31.1034768                                # 1 troy unsiya, gramm
FUNT = 0.45359237                                  # 1 funt, kg
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
OY = "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split()
HAFTA = "dushanba seshanba chorshanba payshanba juma shanba yakshanba".split()
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s, flush=True)


def ol(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "uz,ru;q=0.8,en;q=0.6"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            log(f"  ! {url[:70]} ({i+1}-urinish): {e}")
            time.sleep(4 * (i + 1))
    return None


def son(t):
    return float(re.sub(r"[^\d.,-]", "", t).replace(" ", "").replace(",", "."))


# ---------------------------------------------------------------- DOLLAR (Markaziy bank)

def markaziy_bank(bugun):
    t = ol(f"https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/{bugun:%Y-%m-%d}/")
    if not t:
        return None
    j = json.loads(t)[0]
    log(f"Markaziy bank: {j['Rate']} ({j['Diff']}), {j['Date']}")
    return {"kurs": float(j["Rate"]), "farq": float(j["Diff"]), "sana": j["Date"]}


# ---------------------------------------------------------------- BANKLAR (2 manba, solishtirib)

NOMLAR = {  # sayt yozuvi -> rasmda chiqadigan nom
    "xalq": "Xalq banki", "apex": "Apexbank", "turon": "Turonbank", "brb": "BRB",
    "qishloqqurilish": "BRB", "nbu": "Milliy bank", "ozbekistonmilliy": "Milliy bank",
    "ozsanoatqurilish": "SQB", "sqb": "SQB", "ipakyuli": "Ipak Yo\u2018li", "kdb": "KDB Bank",
    "kdbuzbekistan": "KDB Bank", "ziraat": "Ziraat Bank", "asiaalliance": "Asia Alliance",
    "orientfinans": "Orient Finans", "hamkor": "Hamkorbank", "kapital": "Kapitalbank",
    "ipoteka": "Ipoteka bank", "infin": "Infinbank", "aloqa": "Aloqabank", "asaka": "Asakabank",
    "agro": "Agrobank", "octo": "Octobank", "tenge": "Tenge Bank", "anor": "Anorbank",
    "garant": "Garant bank", "poytaxt": "Poytaxt bank", "davr": "Davr bank", "mk": "MKBank",
    "universal": "Universal bank", "trast": "Trastbank", "hayot": "Hayot bank", "tbc": "TBC Bank",
}


def kalit(nom):
    """Ikki saytdagi bir bankni bir xil kalitga keltiradi: "Xalq Banki" -> "xalq"."""
    k = re.sub(r"[^a-z]", "", re.sub(r"[\u2018\u2019'`\u02bb\u02bc]", "", html.unescape(nom).lower()))
    if k.startswith("ozbekistonmilliy") or k.startswith("uzbekistonmilliy"):
        return "nbu"
    k = re.sub(r"uzbekistan|uzbekiston|ozbekiston", "", k)
    return re.sub(r"banki|bank", "", k)


def bank_uz():
    t = ol("https://bank.uz/uz/currency")
    if not t:
        return None
    m = re.search(r'id="best_USD"(.*?)id="best_RUB"', t, re.S)
    if not m:
        log("  ! bank.uz: USD bloki topilmadi")
        return None
    blok = m.group(1)
    chap, _, ong = blok.partition("bc-inner-blocks-right")
    par = lambda s: [(html.unescape(n).strip(), son(v)) for n, v in re.findall(
        r'<span class="medium-text">\s*([^<]+?)\s*</span>\s*</a>\s*</div>\s*<span class="medium-text[^"]*">\s*([\d ]+)\s*so', s)]
    oladi, sotadi = par(chap), par(ong)
    log(f"bank.uz: {len(oladi)} ta sotib olish, {len(sotadi)} ta sotish kursi")
    return {kalit(n): (n, b, None) for n, b in oladi}, {kalit(n): (n, s, None) for n, s in sotadi}


def qulaykurs():
    t = ol("https://qulaykurs.uz/")
    if not t:
        return None
    oladi, sotadi = {}, {}
    for nom, buy, sell in re.findall(
            r'<tr data-bank="([^"]+)"[^>]*>.*?class="num c-buy">([\d ]+)</td>\s*<td class="num c-sell">([\d ]+)</td>', t, re.S):
        n, k = html.unescape(nom), kalit(html.unescape(nom))
        b, sl = son(buy), son(sell)
        # bir bank bir necha qatorda chiqsa, eng yaxshi kursi olinadi
        if k not in oladi or b > oladi[k][1]:
            oladi[k] = (n, b, None)
        if k not in sotadi or sl < sotadi[k][1]:
            sotadi[k] = (n, sl, None)
    log(f"qulaykurs.uz: {len(oladi)} ta bank")
    return oladi, sotadi


def eng_yaxshi(manbalar, tur):
    """tur='oladi' -> eng yuqori, 'sotadi' -> eng past. Ikki manba tasdiqlagan kurs birinchi o'rinda."""
    i = 0 if tur == "oladi" else 1
    lug = [m[i] for m in manbalar if m]
    barcha = {}
    for l in lug:
        for k, (n, v, _) in l.items():
            barcha.setdefault(k, []).append(v)
    tasdiq, yolgiz = [], []
    for k, vs in barcha.items():
        nom = NOMLAR.get(k, None)
        if not nom:
            for l in lug:
                if k in l:
                    nom = re.sub(r"\s+", " ", l[k][0]).strip()
                    break
        if len(lug) > 1 and len(vs) >= 2:
            if max(vs) - min(vs) <= 5:          # ikki sayt bir xil (5 so'mgacha farq) kursni ko'rsatdi
                tasdiq.append((nom, vs[-1]))     # qulaykurs qiymati: har bank uchun yangilangan vaqti bor
            else:
                log(f"  ~ {nom}: saytlar farq qiladi {vs}, olinmadi")
        else:
            yolgiz.append((nom, vs[0]))
    tartib = (lambda x: -x[1]) if tur == "oladi" else (lambda x: x[1])
    tasdiq.sort(key=tartib)
    yolgiz.sort(key=tartib)
    natija = tasdiq[:3]
    if len(natija) < 3:                          # tasdiqlangan kam bo'lsa, bitta saytdagisi bilan to'ldiriladi
        log(f"  ~ {tur}: tasdiqlangan {len(natija)} ta, bitta manbadagi bilan to'ldirildi")
        natija += [x for x in yolgiz if x[0] not in [n for n, _ in natija]][:3 - len(natija)]
    return natija


# ---------------------------------------------------------------- JAHON BOZORI

def yahoo(belgi):
    t = ol(f"https://query1.finance.yahoo.com/v8/finance/chart/{belgi}?range=5d&interval=1d")
    if not t:
        return None
    r = json.loads(t)["chart"]["result"][0]
    m = r["meta"]
    narx = m["regularMarketPrice"]
    yop = [c for c in r["indicators"]["quote"][0]["close"] if c]
    foiz = m.get("regularMarketChangePercent")
    if foiz is None and len(yop) >= 2:
        foiz = (yop[-1] / yop[-2] - 1) * 100
    vaqt = dt.datetime.fromtimestamp(m["regularMarketTime"], dt.timezone(dt.timedelta(hours=-5)))
    return {"narx": narx, "foiz": foiz, "vaqt": vaqt}


def gold_api(belgi):
    t = ol(f"https://api.gold-api.com/price/{belgi}")
    return json.loads(t)["price"] if t else None


def swissquote(belgi):
    t = ol(f"https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/{belgi}/USD")
    if not t:
        return None
    try:
        j = json.loads(t)
        s = j[0]["spreadProfilePrices"][0]
        return (s["bid"] + s["ask"]) / 2
    except Exception as e:
        log(f"  ! swissquote {belgi}: {e}")
        return None


def cnbc(belgilar):
    t = ol("https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols="
           + "|".join(belgilar) + "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json")
    natija = {}
    if t:
        try:
            for q in json.loads(t)["FormattedQuoteResult"]["FormattedQuote"]:
                natija[q["symbol"]] = float(q["last"].replace(",", ""))
        except Exception as e:
            log(f"  ! cnbc: {e}")
    return natija


def te_brent():
    """Trading Economics: narx va oxirgi kunlik o'zgarish foizi."""
    t = ol("https://tradingeconomics.com/commodity/brent-crude-oil")
    if not t:
        return None, None
    narx = re.search(r'"last":([\d.]+)', t)
    f = re.search(r'Brent (rose|fell) to [\d.]+ USD/Bbl on [^.<]*?(?:up|down) ([\d.]+)%', t)
    foiz = (float(f.group(2)) * (1 if f.group(1) == "rose" else -1)) if f else None
    return (float(narx.group(1)) if narx else None), foiz


def tanla(nom, qiymatlar, oldingi=None):
    """Bir nechta manbadan o'rtadagi qiymat; boshqalardan 3% dan ko'p uzoqlashgani tashlanadi."""
    q = [v for v in qiymatlar if v]
    if not q:
        return None
    o = statistics.median(q)
    q2 = [v for v in q if abs(v / o - 1) <= 0.03] or q
    tashlandi = [v for v in q if v not in q2]
    natija = statistics.median(q2)
    if oldingi and abs(natija / oldingi - 1) > 0.15:       # bir kunda 15% dan ko'p sakrash: shubhali
        raise RuntimeError(f"{nom}: {natija:.2f} kechagidan ({oldingi:.2f}) juda farq qiladi")
    log(f"{nom}: manbalar {[round(v, 3) for v in q]}" + (f", tashlandi {tashlandi}" if tashlandi else "") + f" -> {natija:.3f}")
    return natija


# ---------------------------------------------------------------- OLTIN QUYMA (Markaziy bank)

def quyma():
    t = ol("https://cbu.uz/uz/banknotes-coins/gold-bars/prices/")
    if not t:
        return None
    m = re.search(r">\s*10 gramm\s*</p>\s*</td>\s*<td>\s*<p[^>]*>\s*([\d\s]+)\s*so", t)
    if not m:
        log("  ! quyma narxi topilmadi")
        return None
    v = int(re.sub(r"\D", "", m.group(1)))
    log(f"Markaziy bank quymasi: 10 gramm {v} so'm")
    return v / 10


# ---------------------------------------------------------------- YIG'ISH

def somda(v, kasr=0):
    s = f"{v:,.{kasr}f}".replace(",", " ")
    return s.replace(".", ",")


def dollarda(v):
    return "$" + f"{v:,.2f}".replace(",", " ").replace(".", ",")


def yigish(bugun, oldingi):
    mb = markaziy_bank(bugun)
    if not mb:
        raise RuntimeError("Markaziy bank kursi olinmadi")

    manbalar = [bank_uz(), qulaykurs()]
    if not any(manbalar):
        raise RuntimeError("Bank kurslari olinmadi (bank.uz va qulaykurs.uz)")
    sot = eng_yaxshi(manbalar, "oladi")      # siz sotsangiz: bank oladi
    ol_ = eng_yaxshi(manbalar, "sotadi")     # siz olsangiz: bank sotadi
    log("Sotsangiz:", sot, " Olsangiz:", ol_)
    if len(sot) < 3 or len(ol_) < 3:
        raise RuntimeError("Bank kurslari yetarli emas")

    op = oldingi.get("narxlar", {})
    y = {k: yahoo(s) for k, s in (("oltin", "GC=F"), ("kumush", "SI=F"), ("neft", "BZ=F"), ("mis", "HG=F"))}
    oltin = tanla("Oltin, $/unsiya", [y["oltin"] and y["oltin"]["narx"], gold_api("XAU"), swissquote("XAU")], op.get("oltin"))
    kumush = tanla("Kumush, $/unsiya", [y["kumush"] and y["kumush"]["narx"], gold_api("XAG"), swissquote("XAG")], op.get("kumush"))
    cn = cnbc(["@LCO.1", "@HG.1"])
    te_narx, te_foiz = te_brent()
    # Brent: ICE Brent (CNBC va Trading Economics). Yahoo'dagi BZ=F boshqa birja, faqat ikkalasi ishlamasa olinadi.
    neft = tanla("Neft Brent, $/barrel", [cn.get("@LCO.1"), te_narx], op.get("neft")) \
        or tanla("Neft Brent (zaxira, Yahoo), $/barrel", [y["neft"] and y["neft"]["narx"]], op.get("neft"))
    if te_foiz is not None and y["neft"]:
        y["neft"]["foiz"] = te_foiz
    mis = tanla("Mis, $/funt", [y["mis"] and y["mis"]["narx"], cn.get("@HG.1"), gold_api("HG")], op.get("mis"))
    if None in (oltin, kumush, neft, mis):
        raise RuntimeError("Jahon narxlaridan biri olinmadi")
    foiz = lambda k: round(y[k]["foiz"], 1) if y[k] and y[k]["foiz"] is not None else 0.0
    vaqtlar = [y[k]["vaqt"] for k in y if y[k]]
    bozor_kun = max(vaqtlar) if vaqtlar else bugun

    q = quyma()

    data = {
        "sana": f"{bugun.day}-{OY[bugun.month-1]}, {HAFTA[bugun.weekday()]}",
        "usd": {"kurs": somda(mb["kurs"], 2), "farq": mb["farq"]},
        "sotish": [[n, somda(v)] for n, v in sot],
        "olish": [[n, somda(v)] for n, v in ol_],
        "bozor_sana": f"{bozor_kun.day}-{OY[bozor_kun.month-1]} holati",
        "bozor": [
            {"tur": "oltin", "belgi": "Au", "nom": "Oltin", "birlik": "1 gramm", "narx": dollarda(oltin / UNSIYA), "foiz": foiz("oltin")},
            {"tur": "kumush", "belgi": "Ag", "nom": "Kumush", "birlik": "1 gramm", "narx": dollarda(kumush / UNSIYA), "foiz": foiz("kumush")},
            {"tur": "neft", "belgi": "", "nom": "Neft, Brent", "birlik": "1 barrel", "narx": dollarda(neft), "foiz": foiz("neft")},
            {"tur": "mis", "belgi": "Cu", "nom": "Mis", "birlik": "1 kg", "narx": dollarda(mis / FUNT), "foiz": foiz("mis")},
        ],
        "quyma": {"nom": "Markaziy bank quymasida 1 gramm oltin", "sotish": f"{somda(q)} so'm"} if q else None,
        "manba": "cbu.uz, bank.uz, qulaykurs.uz, jahon birjalari  \u00b7  chorsoo.uz",
    }
    if not data["quyma"]:
        data["quyma"] = {"nom": "Markaziy bank quymasi narxi", "sotish": "bugun e'lon qilinmagan"}

    # o'zgarishi 0,05% dan kichik bo'lsa "o'zgarmadi"
    for b in data["bozor"]:
        if abs(b["foiz"]) < 0.05:
            b["foiz"] = 0.0

    f = mb["farq"]
    belgi = f" (\u25b2 {somda(abs(f), 2)})" if f > 0 else f" (\u25bc {somda(abs(f), 2)})" if f < 0 else ""
    b = {x["tur"]: x for x in data["bozor"]}
    matn = (
        f"<b>\U0001F4B5 Dollar \u2014 {somda(mb['kurs'], 2)} so\u2018m{belgi}</b>\n\n"
        f"\U0001F947 Oltin \u2014 {b['oltin']['narx']} (1 gramm)\n"
        f"\U0001F948 Kumush \u2014 {b['kumush']['narx']} (1 gramm)\n"
        f"\U0001F6E2 Neft \u2014 {b['neft']['narx']} (1 barrel)\n"
        f"\U0001F7E0 Mis \u2014 {b['mis']['narx']} (1 kg)\n\n"
        f"{bugun:%d.%m.%Y}"
    )
    narxlar = {"oltin": oltin, "kumush": kumush, "neft": neft, "mis": mis, "usd": mb["kurs"]}
    return data, matn, narxlar


# ---------------------------------------------------------------- TELEGRAM

def tg(metod, maydonlar, fayl=None):
    token = os.environ["KURS_BOT_TOKEN"]
    url = f"https://api.telegram.org/bot{token}/{metod}"
    if fayl:
        chegara = "----chorsoo" + str(int(time.time() * 1000))
        tana = b""
        for k, v in maydonlar.items():
            tana += f'--{chegara}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        tana += (f'--{chegara}\r\nContent-Disposition: form-data; name="photo"; filename="kurs.jpg"\r\n'
                 f"Content-Type: image/jpeg\r\n\r\n").encode() + open(fayl, "rb").read() + f"\r\n--{chegara}--\r\n".encode()
        req = urllib.request.Request(url, data=tana, headers={"Content-Type": f"multipart/form-data; boundary={chegara}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(maydonlar).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.loads(r.read())
    if not j.get("ok"):
        raise RuntimeError(f"Telegram: {j}")
    return j["result"]


def adminga(matn):
    try:
        if os.environ.get("KURS_BOT_TOKEN") and os.environ.get("ADMIN_CHAT"):
            tg("sendMessage", {"chat_id": os.environ["ADMIN_CHAT"], "text": matn[:4000]})
    except Exception as e:
        log("  ! adminga yuborilmadi:", e)


# ---------------------------------------------------------------- ASOSIY

def main():
    rejim = (sys.argv[1] if len(sys.argv) > 1 else "quruq").strip()
    hozir = dt.datetime.now(TZ)
    bugun = hozir.date()
    oldingi = json.load(open(HOLAT, encoding="utf-8")) if os.path.exists(HOLAT) else {}

    if rejim == "kanal" and oldingi.get("oxirgi_sana") == bugun.isoformat():
        log(f"Bugungi ({bugun}) post allaqachon chiqqan, qayta yuborilmaydi.")
        return

    if rejim == "kanal":
        # erta ishga tushgan bo'lsa, narxlar yangi bo'lishi uchun 06:50 gacha kutadi
        tayyor = dt.datetime.combine(bugun, dt.time(6, 50), TZ)
        kut = (tayyor - dt.datetime.now(TZ)).total_seconds()
        if kut > 0:
            log(f"06:50 gacha {int(kut)} soniya kutiladi")
            time.sleep(kut)

    try:
        data, matn, narxlar = yigish(bugun, oldingi)
    except Exception as e:
        log("XATO:", e)
        if rejim != "quruq":
            adminga(f"\u26a0\ufe0f Chorsoo kurs posti tayyorlanmadi ({bugun:%d.%m.%Y}).\nSabab: {e}\n\nKanalga hech narsa chiqmadi.")
        sys.exit(1)

    json.dump(data, open("kurs_data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open("kurs_matn.txt", "w", encoding="utf-8").write(matn)
    subprocess.run([sys.executable, os.path.join(PAPKA, "shablon.py"), "kurs_data.json", "kurs.png"], check=True)
    from PIL import Image
    Image.open("kurs.png").convert("RGB").save("kurs.jpg", quality=93)
    log("\n--- MATN ---\n" + matn)

    if rejim == "quruq":
        return
    if rejim == "sinov":
        tg("sendPhoto", {"chat_id": os.environ["ADMIN_CHAT"], "caption": "SINOV (kanalga chiqmadi)\n\n" + matn, "parse_mode": "HTML"}, "kurs.jpg")
        log("Sinov posti adminga yuborildi.")
        return

    # kanal: aniq 07:00 gacha kutish (GitHub jadvali ba'zan kechikadi, shuning uchun oldinroq ishga tushadi)
    soat7 = dt.datetime.combine(bugun, dt.time(7, 0), TZ)
    kut = (soat7 - dt.datetime.now(TZ)).total_seconds()
    if kut > 0:
        log(f"07:00 gacha {int(kut)} soniya kutiladi")
        time.sleep(kut)
    tg("sendPhoto", {"chat_id": os.environ["KANAL"], "caption": matn, "parse_mode": "HTML"}, "kurs.jpg")
    log("Kanalga yuborildi:", dt.datetime.now(TZ).strftime("%H:%M:%S"))
    json.dump({"oxirgi_sana": bugun.isoformat(), "narxlar": narxlar}, open(HOLAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
