"""NSE daily F&O bhavcopy for every trading day; keep Nifty options of the current MONTHLY expiry, strikes within ±12% of spot."""
import csv, datetime as dt, io, json, sys, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
out = sys.argv[1]; days = [dt.date.fromisoformat(x) for x in sys.argv[2].split(",")]
UA = {"User-Agent": "Mozilla/5.0"}
def get(url):
    err = None
    for a in range(3):
        try: return zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()))
        except Exception as e: err = e; time.sleep(2)
    raise err
def fetch(d):
    try:
        rows = []; und = None
        if d >= dt.date(2024, 7, 8):
            z = get("https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_%s_F_0000.csv.zip" % d.strftime("%Y%m%d"))
            for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")):
                if r["TckrSymb"] == "NIFTY" and r["FinInstrmTp"] == "IDO":
                    rows.append((r["XpryDt"], float(r["StrkPric"]), r["OptnTp"], float(r["OpnPric"] or 0), float(r["HghPric"] or 0), float(r["LwPric"] or 0), float(r["ClsPric"] or 0)))
                    und = und or float(r["UndrlygPric"] or 0)
        else:
            z = get("https://nsearchives.nseindia.com/content/historical/DERIVATIVES/%d/%s/fo%s%s%dbhav.csv.zip" % (d.year, d.strftime("%b").upper(), d.strftime("%d"), d.strftime("%b").upper(), d.year))
            for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")):
                if r["SYMBOL"] == "NIFTY" and r["INSTRUMENT"] == "OPTIDX":
                    rows.append((dt.datetime.strptime(r["EXPIRY_DT"], "%d-%b-%Y").date().isoformat(), float(r["STRIKE_PR"]), r["OPTION_TYP"], float(r["OPEN"] or 0), float(r["HIGH"] or 0), float(r["LOW"] or 0), float(r["CLOSE"] or 0)))
        exps = sorted({x[0] for x in rows if x[0] >= d.isoformat()})
        last_in_month = {}
        for e in exps: last_in_month[e[:7]] = max(last_in_month.get(e[:7], e), e)
        monthly = sorted(set(last_in_month.values()))
        mexp = monthly[0]
        return d.isoformat(), dict(mexp=mexp, monthly=monthly[:3], rows=[x[1:] for x in rows if x[0] == mexp])
    except Exception as e:
        return d.isoformat(), None
with ThreadPoolExecutor(4) as ex: res = dict(ex.map(fetch, days))
bad = [k for k, v in res.items() if v is None]
json.dump({k: v for k, v in res.items() if v}, open(out, "w")); print("days", len(res) - len(bad), "failed", len(bad), bad[:10])
