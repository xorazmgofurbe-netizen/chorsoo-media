import urllib.request,time,re,sys
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
U=["https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/","https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/2026-12-31/","https://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/2026-12-28/","https://cbu.uz/ru/arkhiv-kursov-valyut/json/","http://cbu.uz/uz/arkhiv-kursov-valyut/json/USD/","https://www.cbu.uz/uz/arkhiv-kursov-valyut/json/USD/",
"https://nbu.uz/en/exchange-rates/json/","https://nbu.uz/uz/exchange-rates/json/","https://bank.uz/uz/currency","https://bank.uz/uz/currency/cb.html","https://bank.uz/uz/currency/usd","https://qulaykurs.uz/","https://kurs.uz/uz","https://dollaruz.biz/","https://goldenpages.uz/kurs/","https://uzex.uz/","https://hamkorbank.uz/en/exchange-rate/","https://open.er-api.com/v6/latest/USD","https://uz.sputniknews.uz/"]
for u in U:
    t0=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"uz,ru;q=0.8"}),timeout=20)
        b=r.read().decode("utf-8","replace")
        print("OK",r.status,round(time.time()-t0,1),len(b),u)
        if len(b)<9000: print("   ",b[:700].replace("\n"," "))
        for m in list(re.finditer(r"12[ \u00a0,.]?[0-9]{3}[.,][0-9]{2}",b))[:6]:
            print("    >",re.sub(r"\s+"," ",b[max(0,m.start()-160):m.end()+60]))
        for m in list(re.finditer(r"(?i)markaziy bank|\bMB kursi|\bЦБ\b|cb_price",b))[:4]:
            print("    #",re.sub(r"\s+"," ",b[max(0,m.start()-80):m.end()+200]))
    except Exception as e: print("XATO",round(time.time()-t0,1),u,e)
