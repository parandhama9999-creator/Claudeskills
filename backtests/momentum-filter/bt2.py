import datetime as dt, json, sys
exec(open(sys.argv[3]).read())   # loads load/prep/stats/size from bt.py
S = load(); days, ic, regime, F = prep(S)
TR = (dt.date(2023,12,8), dt.date(2025,12,7)); TE = (dt.date(2025,12,8), dt.date(2026,12,8)); ALL = (TR[0], TE[1])
ETF_COST = 0.0005  # ETF slippage + spread each side; ETF expense ~0.05%/yr ignored

def index_trend(p, a, b, cap=100000.0):
    ds = [i for i, d in enumerate(days) if a <= d <= b]; cash = cap; units = 0; eq = []; trades = []; entry = None
    for k, i in enumerate(ds):
        px = ic[i]; ma = sma(ic, p["ma"], i)
        want = px > ma * (1 + p["band"])
        out_ = px < ma * (1 - p["band"])
        if units == 0 and want:
            bv = cash / (1 + ETF_COST + 0.002); units = bv / px; cash -= bv + size.charges(bv, 0, "CNC")["total"] + ETF_COST*bv; entry = (days[i], px, bv)
        elif units and out_:
            sv = units * px; c = size.charges(0, sv, "CNC")["total"] + ETF_COST*sv; cash += sv - c
            trades.append(dict(sym="NIFTY", entry_date=entry[0], exit_date=days[i], entry=entry[1], exit=px, qty=units, pnl=sv-c-entry[2], ret=(sv-c)/entry[2]-1)); units = 0
        eq.append((days[i], cash + units*px))
    return trades, eq

def rotation(p, a, b, cap=100000.0):
    D = [d for d in days if a <= d <= b]; cash = cap; pos = {}; eq = []; trades = []; month = None
    px = lambda n, d: F[n]["c"][F[n]["pos"][d]] if d in F[n]["pos"] else None
    for d in D:
        if d.month != month:
            month = d.month
            reg = regime.get(d)
            ranks = []
            for n, f in F.items():
                i = f["pos"].get(d)
                if i is None or i < p["lb"] + 21: continue
                m = f["c"][i-21] / f["c"][i-21-p["lb"]] - 1
                if f["s200"][i] and f["c"][i] > f["s200"][i] and m > 0: ranks.append((m, n))
            ranks.sort(reverse=True); target = [n for _, n in ranks[:p["top"]]] if (reg or not p["regime"]) else []
            for n in list(pos):
                if n not in target or px(n, d) is None:
                    q, e, ed, paid = pos.pop(n); x = px(n, d) or e; sv = q*x
                    c = size.charges(0, sv, "CNC")["total"] + SLIP*sv; cash += sv - c
                    trades.append(dict(sym=n, entry_date=ed, exit_date=d, entry=e, exit=x, qty=q, pnl=sv-c-q*e-paid, ret=(sv-c)/(q*e+paid)-1))
            eqv = cash + sum(q*(px(n, d) or e) for n, (q, e, ed, pd) in pos.items())
            for n in target:
                if n in pos: continue
                x = px(n, d); q = int(min(eqv/p["top"], cash) / (x*1.003))
                if q < 1: continue
                paid = size.charges(q*x, 0, "CNC")["total"] + SLIP*q*x; cash -= q*x + paid; pos[n] = (q, x, d, paid)
        eq.append((d, cash + sum(q*(px(n, d) or e) for n, (q, e, ed, pd) in pos.items())))
    return trades, eq

FAM = {"index_trend": (index_trend, [dict(ma=m, band=bd) for m in (50, 100, 200) for bd in (0.0, 0.01, 0.02)]),
       "rotation":    (rotation,    [dict(lb=lb, top=t, regime=r) for lb in (63, 126, 252) for t in (5, 10) for r in (True, False)])}
res = json.load(open(sys.argv[4]))
f = lambda s: "CAGR %6.1f%%  MaxDD %5.1f%%  PF %5.2f  win %3.0f%%  trades %3d" % (100*s["cagr"], 100*s["mdd"], min(s["pf"], 99), 100*s["win"], s["trades"])
for name, (fn, grid) in FAM.items():
    rr = []
    for p in grid:
        t, e = fn(p, *TR); s = stats(t, e); rr.append((s["cagr"]/max(s["mdd"], 0.05), p, s))
    rr.sort(key=lambda r: -r[0]); sc, p, s = rr[0]
    te = stats(*fn(p, *TE)); at, ae = fn(p, *ALL); al = stats(at, ae)
    print("%-11s %s\n  train %s\n  test  %s\n  3yr   %s" % (name, p, f(s), f(te), f(al)))
    print("  all settings, test CAGR:", sorted(round(100*stats(*fn(q, *TE))["cagr"], 1) for _, q, _ in rr))
    res["strats"][name] = dict(params=p, train=s, test=te, all=al, grid=[dict(p=q, cagr=x["cagr"], mdd=x["mdd"], pf=x["pf"]) for _, q, x in rr],
                               equity=[(str(d), round(v)) for d, v in ae], trades=[{**t, "entry_date": str(t["entry_date"]), "exit_date": str(t["exit_date"])} for t in at])
json.dump(res, open(sys.argv[4], "w"), default=str)
