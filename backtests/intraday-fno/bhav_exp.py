"""Fetch real NSE Nifty option prices for every weekly expiry day (old and new bhavcopy formats)."""
import csv, datetime as dt, io, json, sys, time, urllib.request, zipfile
out, start, end = sys.argv[1], dt.date.fromisoformat(sys.argv[2]), dt.date.fromisoformat(sys.argv[3])
trading = set(dt.date.fromisoformat(x) for x in sys.argv[4].split(","))
UA = {"User-Agent": "Mozilla/5.0"}
def get(url):
    return zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()))
def fetch(d):
    if d >= dt.date(2024, 7, 8):
        z = get("https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_%s_F_0000.csv.zip" % d.strftime("%Y%m%d"))
        rows = []
        for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")):
            if r["TckrSymb"] == "NIFTY" and r["FinInstrmTp"] == "IDO":
                rows.append(dict(exp=r["XpryDt"], k=float(r["StrkPric"]), t=r["OptnTp"], o=float(r["OpnPric"] or 0), h=float(r["HghPric"] or 0),
                                 l=float(r["LwPric"] or 0), c=float(r["ClsPric"] or 0), vol=float(r["TtlTradgVol"] or 0)))
        return rows
    z = get("https://nsearchives.nseindia.com/content/historical/DERIVATIVES/%d/%s/fo%s%s%dbhav.csv.zip" % (d.year, d.strftime("%b").upper(), d.strftime("%d"), d.strftime("%b").upper(), d.year))
    rows = []
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")):
        if r["SYMBOL"] == "NIFTY" and r["INSTRUMENT"] == "OPTIDX":
            rows.append(dict(exp=dt.datetime.strptime(r["EXPIRY_DT"], "%d-%b-%Y").date().isoformat(), k=float(r["STRIKE_PR"]), t=r["OPTION_TYP"],
                             o=float(r["OPEN"] or 0), h=float(r["HIGH"] or 0), l=float(r["LOW"] or 0), c=float(r["CLOSE"] or 0), vol=float(r["CONTRACTS"] or 0)))
    return rows
res = {}; d = start
while d <= end:
    wd = 3 if d < dt.date(2025, 9, 1) else 1
    if d.weekday() == wd:
        cand = d
        while cand not in trading and cand > d - dt.timedelta(days=4): cand -= dt.timedelta(days=1)
        if cand in trading:
            try:
                rows = fetch(cand)
                same = [r for r in rows if r["exp"] == cand.isoformat()]
                if same: res[cand.isoformat()] = same
                else: print("no same-day expiry on", cand)
            except Exception as e: print("fail", cand, e)
            time.sleep(0.4)
    d += dt.timedelta(days=1)
json.dump(res, open(out, "w")); print("expiry days", len(res))
