import csv, io, json, os, sys, time, urllib.request, zipfile
out, dates = sys.argv[1], sys.argv[2:]
rows = {}
for d in dates:
    url = "https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_%s_F_0000.csv.zip" % d.replace("-", "")
    try:
        z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()))
    except Exception as e:
        print("skip", d, e); continue
    keep = []
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")):
        if r.get("TckrSymb") == "NIFTY" and r.get("FinInstrmTp") in ("IDO", "IDF"):
            keep.append({k: r[k] for k in ("FinInstrmTp", "XpryDt", "StrkPric", "OptnTp", "OpnPric", "HghPric", "LwPric", "ClsPric", "UndrlygPric", "TtlTradgVol")})
    rows[d] = keep; time.sleep(0.5)
json.dump(rows, open(out, "w")); print("days", len(rows))
