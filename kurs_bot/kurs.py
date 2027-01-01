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
import datetime as dt, functools, html, json, os, re, statistics, subprocess, sys, time, urllib.error, urllib.request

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


SAHIFA = {}                                        # bir urinish ichida bir sahifa qayta yuklanmaydi


def ol(url, tries=3, timeout=25):
    if SAHIFA.get(url):
        return SAHIFA[url]
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "uz,ru;q=0.8,en;q=0.6"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                SAHIFA[url] = r.read().decode("utf-8", "replace")
                return SAHIFA[url]
        except Exception as e:
            log(f"  ! {url[:70]} ({i+1}-urinish): {e}")
            time.sleep(4 * (i + 1))
    return None


def himoya(zaxira=None):
    """Manba funksiyasi ichida nima xato bo'lsa ham, post yiqilmaydi: o'sha manba "javob bermadi" deb olinadi.
    (2026-12-31 va 2027-01-01 da Yahoo javobida "close" bo'lmagani uchun butun post chiqmagan edi.)"""
    def orash(f):
        @functools.wraps(f)
        def ich(*a, **k):
            try:
                return f(*a, **k)
            except Exception as e:
                log(f"  ! {f.__name__}{a}: kutilmagan javob ({type(e).__name__}: {e}), manba o'tkazib yuborildi")
                return zaxira() if callable(zaxira) else zaxira
        return ich
    return orash


def son(t):
    return float(re.sub(r"[^\d.,-]", "", t).replace(" ", "").replace(",", "."))


# ---------------------------------------------------------------- DOLLAR (Markaziy bank)

def mb_cbu(bugun):
    for url in (f"https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/{bugun:%Y-%m-%d}/",
                "https://cbu.uz/ru/arkhiv-kursov-valyut/json/"):
        t = ol(url, tries=2, timeout=15)
        if not t:
            continue
        try:
            j = next(x for x in json.loads(t) if x["Ccy"] == "USD")
            kurs = float(j["Rate"])
            if not 5000 < kurs < 50000:
                raise ValueError(f"g'alati kurs {kurs}")
            return {"kurs": kurs, "farq": float(j.get("Diff") or 0), "sana": j.get("Date", "")}
        except Exception as e:
            log(f"  ! cbu.uz javobi tushunarsiz: {e}")
    return None


@himoya()
def zx_qulaykurs():
    t = ol("https://qulaykurs.uz/", tries=2)
    uslub = r"Markaziy bank kursi[^<]{0,12}1 dollar = ([\d\s\u00a0]+,\d\d) so.m(?:\s*\(kechagidan\s*([+\-\u2212][\d\s\u00a0]+(?:,\d+)?)\))?"
    m = max(re.finditer(uslub, t), key=lambda x: bool(x.group(2)), default=None) if t else None      # farqi yozilgani afzal
    return (son(m.group(1)), son(m.group(2).replace("\u2212", "-")) if m.group(2) else None) if m else None


@himoya()
def zx_bank_uz():
    t = ol("https://bank.uz/uz/currency", tries=2)
    m = t and re.search(r'<span class="medium-text">\s*(1\d \d{3}\.\d\d)\s*</span>', t)
    return (son(m.group(1)), None) if m else None


@himoya()
def zx_goldenpages():
    t = ol("https://goldenpages.uz/kurs/", tries=2)
    v = [son(x) for x in re.findall(r'<td>\s*<span class="text-nowrap">\s*(1\d \d{3}\.\d\d)\s*</span>', t)] if t else []
    if not v:
        return None
    oldin = [x for x in v if x != v[0] and abs(x / v[0] - 1) < 0.015]      # jadvalda boshqa valyutalar ham bor
    return (v[0], round(v[0] - oldin[0], 2) if oldin else None)


def mb_zaxira():
    """cbu.uz ishlamasa: Markaziy bank kursini ko'chirib turadigan uchta sayt. {sayt: (kurs, farq yoki None)}"""
    n = {"qulaykurs.uz": zx_qulaykurs(), "bank.uz": zx_bank_uz(), "goldenpages.uz": zx_goldenpages()}
    return {k: v for k, v in n.items() if v}


def markaziy_bank(bugun, oldingi):
    mb = mb_cbu(bugun)
    if mb:
        log(f"Markaziy bank: {mb['kurs']} ({mb['farq']}), {mb['sana']}")
        return mb
    z = mb_zaxira()
    log("cbu.uz javob bermadi, zaxira manbalar:", z)
    if not z:
        return None
    qiymat = [k for k, _ in z.values()]
    kurs = max(qiymat, key=qiymat.count)               # ko'pchilik ko'rsatgan kurs
    eski = oldingi.get("narxlar", {}).get("usd")
    if qiymat.count(kurs) < 2 and eski and abs(kurs / eski - 1) > 0.02:
        raise RuntimeError(f"Dollar kursi shubhali: faqat bitta zaxira sayt {kurs} deyapti, oldingisi {eski}")
    farqlar = [f for k, f in z.values() if k == kurs and f is not None]
    if farqlar:
        farq = farqlar[0]
    elif eski == kurs:
        farq = oldingi["narxlar"].get("usd_farq", 0.0)
    else:
        farq = round(kurs - eski, 2) if eski else 0.0
    return {"kurs": kurs, "farq": farq, "sana": f"{bugun:%d.%m.%Y}"}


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


@himoya()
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


@himoya()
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

@himoya()
def yahoo(belgi):
    r = None
    for muddat in ("10d", "1mo"):            # 5d so'rovi bayram kunlari kunlik narxlarsiz keladi (31.12.2026, 01.01.2027)
        t = ol(f"https://query1.finance.yahoo.com/v8/finance/chart/{belgi}?range={muddat}&interval=1d")
        if not t:
            continue
        r = json.loads(t)["chart"]["result"][0]
        if ((r.get("indicators", {}).get("quote") or [{}])[0] or {}).get("close"):
            break
    if not r:
        return None
    m = r["meta"]
    narx = m["regularMarketPrice"]
    kotirovka = (r.get("indicators", {}).get("quote") or [{}])[0] or {}
    yop = [c for c in (kotirovka.get("close") or []) if c]      # bayram kunlari "close" umuman kelmasligi mumkin
    foiz = m.get("regularMarketChangePercent")
    if foiz is None and len(yop) >= 2:
        foiz = (yop[-1] / yop[-2] - 1) * 100
    vaqt = dt.datetime.fromtimestamp(m["regularMarketTime"], dt.timezone(dt.timedelta(hours=-5))) if m.get("regularMarketTime") else None
    return {"narx": narx, "foiz": foiz, "vaqt": vaqt}


@himoya()
def gold_api(belgi):
    t = ol(f"https://api.gold-api.com/price/{belgi}")
    return json.loads(t)["price"] if t else None


@himoya()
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


@himoya(dict)
def cnbc(belgilar):
    t = ol("https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols="
           + "|".join(belgilar) + "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json")
    natija = {}
    if t:
        try:
            for q in json.loads(t)["FormattedQuoteResult"]["FormattedQuote"]:
                f = re.match(r"([+-]?[\d.]+)%", q.get("change_pct") or "")
                natija[q["symbol"]] = (float(q["last"].replace(",", "")), float(f.group(1)) if f else None)
        except Exception as e:
            log(f"  ! cnbc: {e}")
    return natija


@himoya(lambda: (None, None))
def te_brent():
    """Trading Economics: narx va oxirgi kunlik o'zgarish foizi."""
    t = ol("https://tradingeconomics.com/commodity/brent-crude-oil")
    if not t:
        return None, None
    narx = re.search(r'"last":([\d.]+)', t)
    f = re.search(r'Brent (rose|fell) to [\d.]+ USD/Bbl on [^.<]*?(?:up|down) ([\d.]+)%', t)
    foiz = (float(f.group(2)) * (1 if f.group(1) == "rose" else -1)) if f else None
    return (float(narx.group(1)) if narx else None), foiz


def tanla_(nom, qiymatlar, oldingi=None):
    """Bir nechta manbadan o'rtadagi qiymat; boshqalardan 3% dan ko'p uzoqlashgani tashlanadi."""
    q = [v for v in qiymatlar if v]
    if not q:
        return None
    o = statistics.median(q)
    q2 = [v for v in q if abs(v / o - 1) <= 0.03] or q
    tashlandi = [v for v in q if v not in q2]
    natija = statistics.median(q2)
    if oldingi and abs(natija / oldingi - 1) > 0.15 and len(q2) >= 2:
        log(f"  ~ {nom}: {oldingi:.2f} dan {natija:.2f} ga sakragan, lekin {len(q2)} ta manba tasdiqladi, olindi")
    elif oldingi and abs(natija / oldingi - 1) > 0.15:     # bitta manba 15% dan ko'p sakrash ko'rsatsa: shubhali
        raise RuntimeError(f"{nom}: {natija:.2f} kechagidan ({oldingi:.2f}) juda farq qiladi")
    log(f"{nom}: manbalar {[round(v, 3) for v in q]}" + (f", tashlandi {tashlandi}" if tashlandi else "") + f" -> {natija:.3f}")
    return natija


def tanla_yumshoq(nom, qiymatlar, oldingi=None):
    try:
        return tanla_(nom, qiymatlar, oldingi)
    except RuntimeError as e:
        log("  ~", e, "- bugun ko'rsatilmaydi")
        return None


# ---------------------------------------------------------------- OLTIN QUYMA (Markaziy bank)

@himoya()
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


def yigish(bugun, oldingi, yumshoq=False):
    """yumshoq=True: bank kurslari yoki jahon narxlaridan biri topilmasa ham, qolgani bilan post tayyorlanadi."""
    SAHIFA.clear()
    mb = markaziy_bank(bugun, oldingi)
    if not mb:
        raise RuntimeError("Markaziy bank kursi olinmadi (cbu.uz va uchta zaxira sayt)")

    manbalar = [bank_uz(), qulaykurs()]
    if not any(manbalar) and not yumshoq:
        raise RuntimeError("Bank kurslari olinmadi (bank.uz va qulaykurs.uz)")
    sot = eng_yaxshi(manbalar, "oladi") if any(manbalar) else []      # siz sotsangiz: bank oladi
    ol_ = eng_yaxshi(manbalar, "sotadi") if any(manbalar) else []     # siz olsangiz: bank sotadi
    log("Sotsangiz:", sot, " Olsangiz:", ol_)
    if (len(sot) < 3 or len(ol_) < 3) and not yumshoq:
        raise RuntimeError("Bank kurslari yetarli emas")
    tanla = tanla_ if not yumshoq else tanla_yumshoq

    op = oldingi.get("narxlar", {})
    y = {k: yahoo(s) for k, s in (("oltin", "GC=F"), ("kumush", "SI=F"), ("neft", "BZ=F"), ("mis", "HG=F"))}
    oltin = tanla("Oltin, $/unsiya", [y["oltin"] and y["oltin"]["narx"], gold_api("XAU"), swissquote("XAU")], op.get("oltin"))
    kumush = tanla("Kumush, $/unsiya", [y["kumush"] and y["kumush"]["narx"], gold_api("XAG"), swissquote("XAG")], op.get("kumush"))
    cn = cnbc(["@LCO.1", "@HG.1", "@GC.1", "@SI.1"])
    cn_narx = lambda b: cn.get(b, (None, None))[0]
    te_narx, te_foiz = te_brent()
    # Brent: ICE Brent (CNBC va Trading Economics). Yahoo'dagi BZ=F boshqa birja, faqat ikkalasi ishlamasa olinadi.
    neft = tanla("Neft Brent, $/barrel", [cn_narx("@LCO.1"), te_narx], op.get("neft")) \
        or tanla("Neft Brent (zaxira, Yahoo), $/barrel", [y["neft"] and y["neft"]["narx"]], op.get("neft"))
    if y["neft"] or te_foiz is not None:
        y["neft"] = {"narx": None, "vaqt": None, **(y["neft"] or {}), "foiz": te_foiz}      # BZ=F foizi boshqa birjaniki, olinmaydi
    mis = tanla("Mis, $/funt", [y["mis"] and y["mis"]["narx"], cn_narx("@HG.1"), gold_api("HG")], op.get("mis"))
    yoq = [n for n, v in (("oltin", oltin), ("kumush", kumush), ("neft", neft), ("mis", mis)) if v is None]
    if yoq and not yumshoq:
        raise RuntimeError("Jahon narxlari olinmadi: " + ", ".join(yoq))
    def foiz(k):                     # Yahoo'da foiz bo'lmasa CNBC'niki; ikkalasida ham bo'lmasa None (rasmda o'zgarish yozilmaydi)
        f = y[k]["foiz"] if y[k] else None
        if f is None:
            f = cn.get({"oltin": "@GC.1", "kumush": "@SI.1", "neft": "@LCO.1", "mis": "@HG.1"}[k], (None, None))[1]
        return None if f is None else round(f, 1)
    vaqtlar = [y[k]["vaqt"] for k in y if y[k] and y[k]["vaqt"]]
    bozor_kun = max(vaqtlar) if vaqtlar else bugun

    q = quyma()

    data = {
        "sana": f"{bugun.day}-{OY[bugun.month-1]}, {HAFTA[bugun.weekday()]}",
        "usd": {"kurs": somda(mb["kurs"], 2), "farq": mb["farq"]},
        "sotish": [[n, somda(v)] for n, v in sot],
        "olish": [[n, somda(v)] for n, v in ol_],
        "bozor_sana": f"{bozor_kun.day}-{OY[bozor_kun.month-1]} holati",
        "bozor": [x for x in (
            oltin and {"tur": "oltin", "belgi": "Au", "nom": "Oltin", "birlik": "1 gramm", "narx": dollarda(oltin / UNSIYA), "foiz": foiz("oltin")},
            kumush and {"tur": "kumush", "belgi": "Ag", "nom": "Kumush", "birlik": "1 gramm", "narx": dollarda(kumush / UNSIYA), "foiz": foiz("kumush")},
            neft and {"tur": "neft", "belgi": "", "nom": "Neft, Brent", "birlik": "1 barrel", "narx": dollarda(neft), "foiz": foiz("neft")},
            mis and {"tur": "mis", "belgi": "Cu", "nom": "Mis", "birlik": "1 kg", "narx": dollarda(mis / FUNT), "foiz": foiz("mis")},
        ) if x],
        "quyma": {"nom": "Markaziy bank quymasida 1 gramm oltin", "sotish": f"{somda(q)} so'm"} if q else None,
        "manba": "cbu.uz, bank.uz, qulaykurs.uz, jahon birjalari  \u00b7  chorsoo.uz",
    }
    if not data["quyma"]:
        data["quyma"] = {"nom": "Markaziy bank quymasi narxi", "sotish": "bugun e'lon qilinmagan"}

    # o'zgarishi 0,05% dan kichik bo'lsa "o'zgarmadi"
    for b in data["bozor"]:
        if b["foiz"] is not None and abs(b["foiz"]) < 0.05:
            b["foiz"] = 0.0

    f = mb["farq"]
    belgi = f" (\u25b2 {somda(abs(f), 2)})" if f > 0 else f" (\u25bc {somda(abs(f), 2)})" if f < 0 else ""
    qator = {"oltin": ("\U0001F947 Oltin", "1 gramm"), "kumush": ("\U0001F948 Kumush", "1 gramm"),
             "neft": ("\U0001F6E2 Neft", "1 barrel"), "mis": ("\U0001F7E0 Mis", "1 kg")}
    matn = (
        f"<b>\U0001F4B5 Dollar \u2014 {somda(mb['kurs'], 2)} so\u2018m{belgi}</b>\n\n"
        + "".join(f"{qator[x['tur']][0]} \u2014 {x['narx']} ({qator[x['tur']][1]})\n" for x in data["bozor"])
        + f"\n{bugun:%d.%m.%Y}"
    )
    # topilmagan narx o'rnida oxirgi ma'lum qiymat saqlanadi, ertangi solishtirish uchun
    narxlar = {k: (v if v is not None else op.get(k)) for k, v in
               (("oltin", oltin), ("kumush", kumush), ("neft", neft), ("mis", mis), ("usd", mb["kurs"]), ("usd_farq", mb["farq"]))}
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
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:      # Telegram band bo'lsa kutib qayta yuboradi; boshqa xatoda ikki marta chiqmasligi uchun to'xtaydi
            if e.code not in (429, 500, 502, 503) or i == 3:
                raise RuntimeError(f"Telegram {metod}: {e.code} {e.read()[:300]!r}")
            time.sleep(20 * (i + 1))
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
    boshlandi = time.time()          # GitHub ishni 355 daqiqada to'xtatadi, kutish vaqti ham shunga kiradi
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

    # Kanal rejimida taslim bo'lmaydi: har 5 daqiqada, 12:00 gacha (ko'pi bilan 5,5 soat) qayta urinadi.
    # 07:00 dan boshlab yetishmagan bank kursi yoki jahon narxi postni ushlab turmaydi: dollar kursi bo'lsa, post chiqadi.
    oxiri = dt.datetime.combine(bugun, dt.time(12, 0), TZ)
    ogoh, urinish = False, 0
    while True:
        urinish += 1
        hozir = dt.datetime.now(TZ)
        try:
            data, matn, narxlar = yigish(bugun, oldingi, yumshoq=rejim == "kanal" and hozir.time() >= dt.time(7, 0))
            break
        except Exception as e:
            log(f"XATO ({urinish}-urinish):", e)
            hozir = dt.datetime.now(TZ)
            davom = rejim == "kanal" and hozir < oxiri and time.time() - boshlandi < 5.5 * 3600
            if not davom:
                if rejim != "quruq" and (ogoh or urinish == 1 and hozir < oxiri or rejim == "sinov"):
                    adminga(f"\u26a0\ufe0f Chorsoo kurs posti bugun chiqmadi ({bugun:%d.%m.%Y}).\nSabab: {e}")
                sys.exit(1)
            if not ogoh and hozir.time() >= dt.time(7, 0):
                adminga(f"\u23f3 Chorsoo kurs posti kechikyapti ({bugun:%d.%m.%Y}).\nSabab: {e}\n\n"
                        "Har 5 daqiqada o'zim qayta urinaman, 12:00 gacha. Sizdan hech narsa kerak emas.")
                ogoh = True
            time.sleep(300)

    json.dump(data, open("kurs_data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open("kurs_matn.txt", "w", encoding="utf-8").write(matn)
    try:
        subprocess.run([sys.executable, os.path.join(PAPKA, "shablon.py"), "kurs_data.json", "kurs.png"], check=True)
        from PIL import Image
        Image.open("kurs.png").convert("RGB").save("kurs.jpg", quality=93)
        rasm = "kurs.jpg"
    except Exception as e:           # rasm chizilmasa, post matnning o'zi bilan chiqadi
        if rejim != "kanal":
            raise
        log("  ! rasm chizilmadi:", e)
        adminga(f"\u26a0\ufe0f Kurs posti rasmsiz chiqadi, rasm chizilmadi: {e}")
        rasm = None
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
    if rasm:
        tg("sendPhoto", {"chat_id": os.environ["KANAL"], "caption": matn, "parse_mode": "HTML"}, rasm)
    else:
        tg("sendMessage", {"chat_id": os.environ["KANAL"], "text": matn, "parse_mode": "HTML"})
    log("Kanalga yuborildi:", dt.datetime.now(TZ).strftime("%H:%M:%S"))
    json.dump({"oxirgi_sana": bugun.isoformat(), "narxlar": narxlar}, open(HOLAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
