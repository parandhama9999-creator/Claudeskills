import datetime as dt, json, sys
sys.argv = [sys.argv[0]] + sys.argv[1:]
exec(open(sys.argv[3]).read())
S = load(); days, ic, regime, F = prep(S)
TR = (dt.date(2023,12,8), dt.date(2025,12,7)); TE = (dt.date(2025,12,8), dt.date(2026,12,8)); ALL = (TR[0], TE[1])
def bench(a, b):
    ds = [i for i, d in enumerate(days) if a <= d <= b]; x = ic[ds[0]]; peak=0; mdd=0
    for i in ds: peak=max(peak, ic[i]); mdd=max(mdd, 1-ic[i]/peak)
    yrs=(days[ds[-1]]-days[ds[0]]).days/365.25; t=ic[ds[-1]]/x
    return dict(total=t-1, cagr=t**(1/yrs)-1, mdd=mdd)
out = {"bench": {k: bench(*v) for k, v in dict(train=TR, test=TE, all=ALL).items()}, "strats": {}, "universe": len(F)}
for name, st in STRATS.items():
    res = []
    for p in GRID[name]:
        tr, eq = run(days, regime, F, st, p, *TR); s = stats(tr, eq)
        score = s["cagr"]/max(s["mdd"], 0.05) if s["trades"] >= 30 else -9
        res.append((score, p, s))
    res.sort(key=lambda r: -r[0]); best = res[0]
    te_tr, te_eq = run(days, regime, F, st, best[1], *TE); te = stats(te_tr, te_eq)
    al_tr, al_eq = run(days, regime, F, st, best[1], *ALL); al = stats(al_tr, al_eq)
    out["strats"][name] = dict(params=best[1], train=best[2], test=te, all=al,
        grid=[dict(p=p, cagr=s["cagr"], mdd=s["mdd"], pf=s["pf"]) for _, p, s in res],
        equity=[(str(d), round(e)) for d, e in al_eq], trades=[{**t, "entry_date": str(t["entry_date"]), "exit_date": str(t["exit_date"])} for t in al_tr])
    f = lambda s: "CAGR %6.1f%%  MaxDD %5.1f%%  PF %4.2f  win %3.0f%%  trades %3d" % (100*s["cagr"], 100*s["mdd"], s["pf"], 100*s["win"], s["trades"])
    print("%-9s %s\n  train %s\n  test  %s\n  3yr   %s" % (name, best[1], f(best[2]), f(te), f(al)))
    print("  grid test-period spread not shown; train CAGR range %.1f%%..%.1f%%" % (100*min(r[2]["cagr"] for r in res), 100*max(r[2]["cagr"] for r in res)))
for k, b in out["bench"].items(): print("Nifty %-5s CAGR %5.1f%%  MaxDD %5.1f%%" % (k, 100*b["cagr"], 100*b["mdd"]))
json.dump(out, open(sys.argv[4], "w"), default=str)
