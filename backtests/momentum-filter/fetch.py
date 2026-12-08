import csv, json, os, sys, time, urllib.request, urllib.parse
lst, out = sys.argv[1], sys.argv[2]
syms = [r["Symbol"] for r in csv.DictReader(open(lst))] + ["^NSEI"]
for s in syms:
    p = os.path.join(out, s.replace("^", "_") + ".json")
    if os.path.exists(p): continue
    y = s if s.startswith("^") else s + ".NS"
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=5y&interval=1d&events=splits" % urllib.parse.quote(y)
    for a in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
            d = json.load(r)["chart"]["result"][0]; break
        except Exception as e:
            print("retry", s, e); time.sleep(3); d = None
    if not d: print("FAIL", s); continue
    q = d["indicators"]["quote"][0]; adj = d["indicators"].get("adjclose", [{}])[0].get("adjclose")
    json.dump({"t": d["timestamp"], "o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "v": q["volume"]}, open(p, "w"))
    time.sleep(0.4)
print("files", len(os.listdir(out)))
