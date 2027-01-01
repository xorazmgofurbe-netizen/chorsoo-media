import json, re, sys, datetime as dt
sys.path.insert(0, "kurs_bot")
import kurs
print("##### CNBC")
t = kurs.ol("https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=@GC.1|@SI.1|@HG.1|@LCO.1|XAU=|XAG=&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json")
for q in json.loads(t)["FormattedQuoteResult"]["FormattedQuote"]:
    print({k: q.get(k) for k in ("symbol", "name", "last", "last_time", "change", "change_pct", "previous_day_closing", "open", "high", "low", "expiration_date", "settlePrice", "settleDate")})
print("##### YAHOO")
for b in ("GC=F", "SI=F", "BZ=F", "HG=F", "HGH27.CMX", "HGF27.CMX"):
    for rg in ("5d", "10d", "1mo"):
        t = kurs.ol(f"https://query1.finance.yahoo.com/v8/finance/chart/{b}?range={rg}&interval=1d", tries=1)
        try:
            r = json.loads(t)["chart"]["result"][0]; m = r["meta"]
            c = (r["indicators"]["quote"][0] or {}).get("close") or []
            ts = r.get("timestamp") or []
            print(b, rg, m.get("regularMarketPrice"), dt.datetime.utcfromtimestamp(m["regularMarketTime"]), m.get("shortName"), [(f"{dt.datetime.utcfromtimestamp(x):%d.%m}", y and round(y, 3)) for x, y in zip(ts, c)][-9:])
        except Exception as e:
            print(b, rg, type(e).__name__, e, str(t)[:150])
print("##### TE")
for s in ("gold", "silver", "copper", "brent-crude-oil"):
    t = kurs.ol(f"https://tradingeconomics.com/commodity/{s}", tries=1) or ""
    print(s, re.findall(r'"last":([\d.]+)', t)[:2], [x[:330] for x in re.findall(r'(?:Gold|Silver|Copper|Brent) (?:rose|fell|increased|decreased|traded|was)[^<]{0,330}', t)[:2]])
print("##### gold-api HG"); print(kurs.ol("https://api.gold-api.com/price/HG"))
