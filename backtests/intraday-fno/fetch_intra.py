import csv, json, os, sys, time, urllib.request, urllib.parse
lst, out, interval, rng = sys.argv[1:5]
os.makedirs(out, exist_ok=True)
syms = [r["Symbol"] for r in csv.DictReader(open(lst))] + ["^NSEI"]
fail = []
for s in syms:
    p = os.path.join(out, s.replace("^", "_") + ".json")
    if os.path.exists(p): continue
    y = s if s.startswith("^") else s + ".NS"
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=%s&interval=%s" % (urllib.parse.quote(y), rng, interval)
    d = None
    for a in range(3):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]; break
        except Exception as e:
            time.sleep(3)
    if not d or "timestamp" not in d: fail.append(s); continue
    q = d["indicators"]["quote"][0]
    json.dump({"t": d["timestamp"], "o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "v": q["volume"]}, open(p, "w"))
    time.sleep(0.4)
print(interval, "files", len(os.listdir(out)), "failed", fail)
