import datetime as dt, json, sys
exec(open(sys.argv[1]).read()); I = {}; exec(open(sys.argv[2]).read(), I)
H = I["load_intraday"](sys.argv[3]); V = I["load_intraday"](sys.argv[4]); E = json.load(open(sys.argv[5]))
nifty, vix = H["_NSEI"], V["_INDIAVIX"]; stats = I["stats"]
SPLIT = dt.date(2025, 12, 8)
def sim(wing_pct, use_real, risk=0.02, cap=500000.0, sl=None):
    eq = cap; curve = []; trades = []
    for ds in sorted(E):
        d = dt.date.fromisoformat(ds)
        if d not in nifty or d not in vix: continue
        S0 = nifty[d][0][0]; K = atm(S0); W = max(50, round(S0*wing_pct/50)*50); L = lot_size(d)
        legs = [(-1, K, "CE"), (-1, K, "PE"), (1, K+W, "CE"), (1, K-W, "PE")]
        if use_real:
            g = {(r["k"], r["t"]): r for r in E[ds]}
            if any((k, t) not in g or g[(k, t)]["o"] <= 0 or g[(k, t)]["c"] <= 0 for _, k, t in legs): continue
            po = {(k, t): g[(k, t)]["o"] for _, k, t in legs}; pc = {(k, t): g[(k, t)]["c"] for _, k, t in legs}
        else:
            po = {(k, t): price(S0, k, d, 0, vix[d][0][0], t[0]) for _, k, t in legs}
            pc = {(k, t): price(nifty[d][5][3], k, d, 6, vix[d][5][3], t[0]) for _, k, t in legs}
        credit = sum(-q*po[(k, t)] for q, k, t in legs); maxloss = W - credit
        if credit <= 0 or maxloss <= 0: continue
        lots = int(min(eq*0.8/(W*L*1.1), eq*risk/(maxloss*L)))
        if lots < 1: continue
        u = lots*L
        gross = sum(q*(pc[(k, t)] - po[(k, t)]) for q, k, t in legs)*u
        sold = sum(po[(k, t)] for q, k, t in legs if q < 0)*u; bought = sum(po[(k, t)] for q, k, t in legs if q > 0)*u
        cost = 2*opt_cost(bought, sold) + sum(2*oslip(po[(k, t)]) for _, k, t in legs)*u
        pnl = gross - cost; eq += pnl; curve.append((d, eq))
        trades.append(dict(date=ds, strike=K, wing=W, credit=round(credit, 1), lots=lots, lot=L, pnl=round(pnl), r=0, ret=pnl/(eq-pnl),
                           close_cost=round(-sum(q*pc[(k, t)] for q, k, t in legs), 1)))
    return trades, curve
def split(tr, cv, a, b):
    t = [x for x in tr if a <= x["date"] <= b]; c = [x for x in cv if a <= str(x[0]) <= b]
    if not c: return None
    base = c[0][1] - t[0]["pnl"] if t else c[0][1]
    c2 = [(d_, e*500000.0/base) for d_, e in c]
    return stats(t, c2, 500000.0)
f = lambda s: "CAGR %6.1f%% MaxDD %5.1f%% PF %4.2f win %3.0f%% n=%3d" % (100*s["cagr"], 100*s["mdd"], min(s["pf"], 99), 100*s["win"], s["trades"])
out = {}
for w in (0.005, 0.01, 0.015, 0.02):
    for real in (True, False):
        tr, cv = sim(w, real)
        a = split(tr, cv, "2023-12-21", "2025-12-07"); b = split(tr, cv, "2025-12-08", "2026-12-31"); al = stats(tr, cv, 500000.0)
        print("wing %.1f%% %-6s | train %s | test %s | all %s" % (100*w, "REAL" if real else "model", f(a), f(b), f(al)))
        out["%s_%s" % (w, "real" if real else "model")] = dict(trades=tr, curve=[(str(d), round(e)) for d, e in cv])
json.dump(out, open(sys.argv[6], "w"))
