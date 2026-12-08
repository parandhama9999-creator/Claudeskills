"""Short straddle / strangle (naked or hedged), per-leg stop-loss, on REAL NSE daily option prices (open entry, close exit)."""
import datetime as dt, itertools, json, sys
exec(open(sys.argv[1]).read()); I = {}; exec(open(sys.argv[2]).read(), I)
H = I["load_intraday"](sys.argv[3]); B = json.load(open(sys.argv[4])); stats = I["stats"]
nifty = H["_NSEI"]; CAP = 500000.0; SL_SLIP = 0.01

def sim(otm, hedge, days, sl, slip_mult=1.0):
    eq = CAP; curve = []; trades = []
    for ds in sorted(B):
        d = dt.date.fromisoformat(ds); bd = B[ds]
        if d not in nifty: continue
        is_exp = bd["exp"] == ds
        if days == "expiry" and not is_exp: continue
        g = {(k, t): (o, h, l, c) for k, t, o, h, l, c in bd["rows"]}
        S0 = nifty[d][0][0]; L = lot_size(d)
        kc, kp = atm(S0*(1+otm)), atm(S0*(1-otm))
        legs = [(-1, kc, "CE"), (-1, kp, "PE")]
        if hedge:
            W = round(S0*hedge/50)*50; legs += [(1, kc+W, "CE"), (1, kp-W, "PE")]
        if any((k, t) not in g or g[(k, t)][0] <= 0 or g[(k, t)][3] <= 0 for _, k, t in legs): continue
        lots = int(eq*0.8 / ((0.14 if is_exp else 0.12)*S0*L))
        if lots < 1: continue
        u = lots*L; gross = 0.0; cost = 0.0; stops = 0
        for q, k, t in legs:
            o, h, l, c = g[(k, t)]
            x = c
            if q < 0 and sl and h >= o*(1+sl): x = o*(1+sl)*(1+SL_SLIP); stops += 1
            gross += q*(x - o)*u
            buy, sell = (x*u, o*u) if q < 0 else (o*u, x*u)
            cost += opt_cost(buy, sell) + slip_mult*(oslip(o) + oslip(x))*u
        pnl = gross - cost; eq += pnl; curve.append((d, eq))
        trades.append(dict(date=ds, pnl=round(pnl), r=0, lots=lots, stops=stops, expiry=is_exp))
    return trades, curve

def seg(tr, cv, a, b):
    t = [x for x in tr if a <= x["date"] <= b]; c = [x for x in cv if a <= str(x[0]) <= b]
    if len(c) < 5: return None
    base = c[0][1] - t[0]["pnl"]; return stats(t, [(d, e*CAP/base) for d, e in c], CAP)

if __name__ == "__main__":
    rows = []
    for otm, hedge, days, sl in itertools.product((0.0, 0.01, 0.015, 0.02), (None, 0.015), ("all", "expiry"), (None, 0.25, 0.5, 1.0)):
        tr, cv = sim(otm, hedge, days, sl)
        if not tr: continue
        a = seg(tr, cv, "2023-12-21", "2025-12-07"); b = seg(tr, cv, "2025-12-08", "2026-12-31"); al = stats(tr, cv, CAP)
        rows.append(dict(structure=("straddle" if otm == 0 else "strangle %.1f%%" % (100*otm)), hedge="wings 1.5%" if hedge else "naked", days=days,
                         stop_loss="none" if not sl else "%d%% per leg" % (100*sl), otm=otm, hedge_w=hedge, sl=sl,
                         train_cagr=a["cagr"], train_mdd=a["mdd"], test_cagr=b["cagr"], test_mdd=b["mdd"], all_cagr=al["cagr"], all_mdd=al["mdd"],
                         pf=al["pf"], win=al["win"], trades=al["trades"], worst_day=min(t["pnl"] for t in tr),
                         losing_days=sum(t["pnl"] < 0 for t in tr)))
    json.dump(rows, open(sys.argv[5], "w"))
    rows.sort(key=lambda r: -r["train_cagr"]/max(r["train_mdd"], 0.03))
    print("%-14s %-10s %-6s %-12s | %-14s | %-14s | %-14s | PF   win  worst day  lose/n" % ("structure", "hedge", "days", "stop", "train CAGR/DD", "test CAGR/DD", "3yr CAGR/DD"))
    for r in rows:
        print("%-14s %-10s %-6s %-12s | %6.1f%%/%5.1f%% | %6.1f%%/%5.1f%% | %6.1f%%/%5.1f%% | %4.2f %3.0f%% %9d  %d/%d" % (
            r["structure"], r["hedge"], r["days"], r["stop_loss"], 100*r["train_cagr"], 100*r["train_mdd"], 100*r["test_cagr"], 100*r["test_mdd"],
            100*r["all_cagr"], 100*r["all_mdd"], min(r["pf"], 99), 100*r["win"], r["worst_day"], r["losing_days"], r["trades"]))
