"""Monthly-expiry Nifty option selling on REAL NSE daily prices. Enter at a leg's open on the entry day, hold to the
monthly expiry close; optional per-leg stop checked against each day's high (filled 1% worse)."""
import datetime as dt, itertools, json, sys
exec(open(sys.argv[1]).read()); I = {}; exec(open(sys.argv[2]).read(), I)
H = I["load_intraday"](sys.argv[3]); B = json.load(open(sys.argv[4])); stats = I["stats"]
nifty = H["_NSEI"]; CAP = 500000.0; SL_SLIP = 0.01
series = {}
for ds in sorted(B): series.setdefault(B[ds]["mexp"], []).append(ds)
series = {e: v for e, v in series.items() if v[-1] == e}   # only series whose expiry day is in the data

def sim(otm, wing, entry, sl, slip_mult=1.0):
    eq = CAP; out = []; curve = []
    for e in sorted(series):
        days = series[e]
        i0 = 0 if entry == "start" else max(0, len(days) - 1 - entry)
        d0 = dt.date.fromisoformat(days[i0])
        if d0 not in nifty: continue
        S0 = nifty[d0][0][0]; L = lot_size(d0)
        kc, kp = atm(S0*(1+otm)), atm(S0*(1-otm))
        legs = [(-1, kc, "CE"), (-1, kp, "PE")]
        if wing: W = round(S0*wing/50)*50; legs += [(1, kc+W, "CE"), (1, kp-W, "PE")]
        g0 = {(k, t): (o, h, l, c) for k, t, o, h, l, c in B[days[i0]]["rows"]}
        if any((k, t) not in g0 or g0[(k, t)][0] <= 0 for _, k, t in legs): continue
        lots = int(eq*0.8/(0.12*S0*L))
        if lots < 1: continue
        u = lots*L; ent = {(k, t): g0[(k, t)][0] for _, k, t in legs}; ext = {}; last = dict(ent); stops = 0
        for ds in days[i0:]:
            g = {(k, t): (o, h, l, c) for k, t, o, h, l, c in B[ds]["rows"]}
            for q, k, t in legs:
                if (k, t) in ext or (k, t) not in g: continue
                o, h, l, c = g[(k, t)]
                if q < 0 and sl and h >= ent[(k, t)]*(1+sl):
                    lvl = ent[(k, t)]*(1+sl); fill = o if (ds != days[i0] and o >= lvl) else lvl   # overnight gap: filled at the open
                    ext[(k, t)] = fill*(1+SL_SLIP); stops += 1; continue
                if c > 0: last[(k, t)] = c
        for q, k, t in legs: ext.setdefault((k, t), last[(k, t)])
        gross = sum(q*(ext[(k, t)] - ent[(k, t)]) for q, k, t in legs)*u
        cost = 0.0
        for q, k, t in legs:
            a, b = ent[(k, t)], ext[(k, t)]
            buy, sell = (b*u, a*u) if q < 0 else (a*u, b*u)
            cost += opt_cost(buy, sell) + slip_mult*(oslip(a) + oslip(b))*u
        pnl = gross - cost; eq += pnl
        out.append(dict(date=e, entry_day=days[i0], pnl=round(pnl), ret=pnl/(eq-pnl), r=0, lots=lots, stops=stops,
                        credit=round(sum(-q*ent[(k, t)] for q, k, t in legs), 1)))
        curve.append((dt.date.fromisoformat(e), eq))
    return out, curve

def mstats(tr, curve):
    if not tr: return None
    v = [CAP] + [e for _, e in curve]; pk = v[0]; dd = 0
    for x in v: pk = max(pk, x); dd = max(dd, 1-x/pk)
    yrs = (curve[-1][0] - dt.date.fromisoformat(tr[0]["entry_day"])).days/365.25
    gl = -sum(t["pnl"] for t in tr if t["pnl"] < 0)
    return dict(cagr=(v[-1]/CAP)**(1/max(yrs, 0.25))-1, mdd=dd, win=sum(t["pnl"] > 0 for t in tr)/len(tr), n=len(tr),
                worst=min(t["ret"] for t in tr), pf=sum(t["pnl"] for t in tr if t["pnl"] > 0)/gl if gl else 99)
def part(tr, cv, a, b):
    idx = [i for i, t in enumerate(tr) if a <= t["date"] <= b]
    if not idx: return None
    base = cv[idx[0]][1] - tr[idx[0]]["pnl"]
    t2 = tr[idx[0]:idx[-1]+1]; c2 = [(d, e*CAP/base) for d, e in cv[idx[0]:idx[-1]+1]]
    return mstats(t2, c2)

if __name__ == "__main__":
    print("monthly series:", len(series), min(series), "..", max(series))
    rows = []
    for otm, wing, entry, sl in itertools.product((0.0, 0.02, 0.03, 0.05), (None, 0.02), ("start", 10, 5), (None, 0.5, 1.0)):
        tr, cv = sim(otm, wing, entry, sl)
        if len(tr) < 10: continue
        a = part(tr, cv, "2023-01-01", "2025-12-07"); b = part(tr, cv, "2025-12-08", "2027-01-01"); al = mstats(tr, cv)
        rows.append(dict(structure="straddle" if otm == 0 else "strangle %d%%" % round(100*otm), hedge="condor wings 2%" if wing else "naked",
                         entry="series start" if entry == "start" else "%d days before expiry" % entry, stop="none" if not sl else "%d%% per leg" % round(100*sl),
                         otm=otm, wing=wing, entry_k=entry, sl=sl, train=a, test=b, all=al))
    json.dump(rows, open(sys.argv[5], "w"))
    rows.sort(key=lambda r: -(r["train"]["cagr"]/max(r["train"]["mdd"], 0.03)) if r["train"] else 9)
    print("%-12s %-16s %-21s %-12s | train CAGR/DD  | test CAGR/DD   | 3yr CAGR/DD    win  worst month  n" % ("structure", "hedge", "entry", "stop"))
    for r in rows:
        a, b, al = r["train"], r["test"], r["all"]
        print("%-12s %-16s %-21s %-12s | %6.1f%%/%5.1f%% | %6.1f%%/%5.1f%% | %6.1f%%/%5.1f%% %4.0f%% %6.1f%% %3d" % (r["structure"], r["hedge"], r["entry"], r["stop"],
              100*a["cagr"], 100*a["mdd"], 100*b["cagr"], 100*b["mdd"], 100*al["cagr"], 100*al["mdd"], 100*al["win"], 100*al["worst"], al["n"]))
