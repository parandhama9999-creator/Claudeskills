import datetime as dt, json, sys
exec(open(sys.argv[1]).read())
H = load_intraday(sys.argv[2]); D = load_daily(sys.argv[3]); size = load_size(sys.argv[4]); idx = H["_NSEI"]
days = sorted(idx); print("days", len(days), days[0], days[-1], "stocks", len(H)-1)
TR = (days[0], dt.date(2025, 12, 7)); TE = (dt.date(2025, 12, 8), days[-1]); ALL = (days[0], days[-1])
f = lambda s: "CAGR %6.1f%% MaxDD %5.1f%% PF %4.2f win %3.0f%% avgR %+.2f trades %4d" % (100*s["cagr"], 100*s["mdd"], min(s["pf"], 99), 100*s["win"], s["avg_r"], s["trades"])
res = {}
for name, grid in GRID.items():
    rr = []
    for p in grid:
        t, c = run(H, D, idx, size, name, p, *TR); s = stats(t, c)
        if s["trades"] >= 100: rr.append((s["cagr"]/max(s["mdd"], 0.03), p, s))
    rr.sort(key=lambda r: -r[0])
    print("== %s: %d settings, %d with >=100 trades; train CAGR best %.1f%% median %.1f%%" % (name, len(grid), len(rr), 100*rr[0][2]["cagr"], 100*sorted(r[2]["cagr"] for r in rr)[len(rr)//2]))
    for sc, p, s in rr[:3]:
        te = stats(*run(H, D, idx, size, name, p, *TE))
        print("  ", p, "\n     train", f(s), "\n     test ", f(te))
    res[name] = [(p, s) for _, p, s in rr]
json.dump(res, open(sys.argv[5], "w"), default=str)
