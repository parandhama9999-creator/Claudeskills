import datetime as dt, json, math, sys
exec(open(sys.argv[1]).read()); I = {}; exec(open(sys.argv[2]).read(), I)
H = I["load_intraday"](sys.argv[3]); V = I["load_intraday"](sys.argv[4]); B = json.load(open(sys.argv[5]))
nifty, vix = H["_NSEI"], V["_INDIAVIX"]
def T_trading(d, h, exp):
    days_after = sum(1 for k in range(1, (exp-d).days+1) if (d+dt.timedelta(k)).weekday() < 5)
    return max((SESSION_H - h) + SESSION_H*days_after, 0.05) / (252*SESSION_H)
res = []
for ds, rows in B.items():
    d = dt.date.fromisoformat(ds)
    if d not in nifty or d not in vix: continue
    opts = [r for r in rows if r["FinInstrmTp"] == "IDO" and float(r["TtlTradgVol"] or 0) > 0]
    exps = sorted({r["XpryDt"] for r in opts}); exp = dt.date.fromisoformat(exps[0])
    S0, S1 = nifty[d][0][0], nifty[d][6][3]; v0, v1 = vix[d][0][0], vix[d][6][3]
    K = atm(S0)
    g = {(float(r["StrkPric"]), r["OptnTp"]): r for r in opts if r["XpryDt"] == exps[0]}
    if (K, "CE") not in g or (K, "PE") not in g: continue
    ro = float(g[(K, "CE")]["OpnPric"]) + float(g[(K, "PE")]["OpnPric"]); rc = float(g[(K, "CE")]["ClsPric"]) + float(g[(K, "PE")]["ClsPric"])
    def model(tfun):
        o = bs(S0, K, tfun(d, 0, exp), iv_at(v0, S0, K, "C"), "C") + bs(S0, K, tfun(d, 0, exp), iv_at(v0, S0, K, "P"), "P")
        c = bs(S1, K, tfun(d, SESSION_H, exp), iv_at(v1, S1, K, "C"), "C") + bs(S1, K, tfun(d, SESSION_H, exp), iv_at(v1, S1, K, "P"), "P")
        return o, c
    cal = model(lambda d_, h, e: max(((e-d_).days + max(SESSION_H-h, 0)/SESSION_H*(6.25/24)), 0.25/24)/365)
    trd = model(T_trading)
    res.append((ds, (exp-d).days, S0, S1, K, ro, rc, cal, trd))
print("date        dte  real open->close   calendar model    trading-time model")
for ds, dte, S0, S1, K, ro, rc, cal, trd in res:
    print("%s %3d   %6.1f -> %6.1f   %6.1f -> %6.1f   %6.1f -> %6.1f" % (ds, dte, ro, rc, cal[0], cal[1], trd[0], trd[1]))
n = len(res); f = lambda i: sum(r[i] for r in res)/n
print("\nmean straddle change open->close: real %.1f | calendar %.1f | trading %.1f  (n=%d)" % (
    sum(r[6]-r[5] for r in res)/n, sum(r[7][1]-r[7][0] for r in res)/n, sum(r[8][1]-r[8][0] for r in res)/n, n))
print("mean close level: real %.1f | calendar %.1f | trading %.1f" % (f(6), sum(r[7][1] for r in res)/n, sum(r[8][1] for r in res)/n))
print("mean abs error at close: calendar %.1f | trading %.1f" % (sum(abs(r[7][1]-r[6]) for r in res)/n, sum(abs(r[8][1]-r[6]) for r in res)/n))
