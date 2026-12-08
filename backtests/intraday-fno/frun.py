import datetime as dt, json, sys
exec(open(sys.argv[1]).read()); IBT = {}; exec(open(sys.argv[2]).read(), IBT)
fno_run, fno_grid = run, GRID
H = IBT["load_intraday"](sys.argv[3]); V = IBT["load_intraday"](sys.argv[4])
nifty = H["_NSEI"]; vix = V["_INDIAVIX"]; stats = IBT["stats"]
days = sorted(nifty); TR = (days[0], dt.date(2025, 12, 7)); TE = (dt.date(2025, 12, 8), days[-1])
print("days", len(days), "vix days", len(vix))
f = lambda s: "CAGR %6.1f%% MaxDD %5.1f%% PF %4.2f win %3.0f%% trades %3d" % (100*s["cagr"], 100*s["mdd"], min(s["pf"], 99), 100*s["win"], s["trades"])
st2 = lambda t, c: stats([{**x, "r": 0} for x in t], c, 500000.0)
out = {}
for name, grid in fno_grid.items():
    rr = []
    for p in grid:
        t, c = fno_run(nifty, vix, name, p, *TR); s = st2(t, c)
        if s["trades"] >= 60: rr.append((s["cagr"]/max(s["mdd"], 0.03), p, s))
    rr.sort(key=lambda r: -r[0])
    cg = sorted(r[2]["cagr"] for r in rr)
    print("== %s: %d settings; train CAGR best %.1f%% median %.1f%% worst %.1f%%" % (name, len(rr), 100*cg[-1], 100*cg[len(cg)//2], 100*cg[0]))
    tests = []
    for sc, p, s in rr:
        te = st2(*fno_run(nifty, vix, name, p, *TE)); tests.append(te["cagr"])
    for (sc, p, s), te in list(zip(rr, tests))[:3]:
        print("  ", p, "\n     train", f(s), "\n     test  CAGR %6.1f%%" % (100*te))
    print("   test CAGR across all settings: median %.1f%%, share positive %.0f%%" % (100*sorted(tests)[len(tests)//2], 100*sum(x > 0 for x in tests)/len(tests)))
    out[name] = [dict(p=p, train=s, test_cagr=te) for (sc, p, s), te in zip(rr, tests)]
json.dump(out, open(sys.argv[5], "w"), default=str)
