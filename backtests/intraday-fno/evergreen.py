"""Consistency across time and market regimes for every strategy family tested."""
import datetime as dt, json, statistics as st, sys
T = sys.argv[1]; BT = sys.argv[2]
sys.argv = ["x", T + "/fno.py", T + "/ibt.py", BT + "/h1", BT + "/bhav/all_days.json", "/dev/null"]
exec(open(T + "/sellgrid.py").read().split('if __name__ == "__main__":')[0])
sell_sim = sim
E = json.load(open(BT + "/bhav/expiry_days.json"))
sys.argv = ["x", T + "/fno.py", T + "/ibt.py", BT + "/h1", BT + "/vixh1", BT + "/bhav/expiry_days.json", "/dev/null"]
exec(open(T + "/realfly.py").read().split("out = {}")[0])
fly_sim = sim
V = I["load_intraday"](BT + "/vixh1")["_INDIAVIX"]
R = json.load(open(BT + "/results.json"))
curves = {}
mom = [(dt.date.fromisoformat(d), v) for d, v in R["strats"]["rotation"]["equity"]]
curves["Delivery: momentum + market filter"] = mom
nif = sorted(nifty); curves["Nifty 50 buy and hold"] = [(d, 100000*nifty[d][6][3]/nifty[nif[0]][0][0]) for d in nif]
def cv(tc, cap): return [(d, e) for d, e in tc[1]], cap
for name, args in [("F&O: straddle, expiry days, 50% SL", (0.0, None, "expiry", 0.5)), ("F&O: strangle 1.5%, expiry days, no SL", (0.015, None, "expiry", None)),
                   ("F&O: straddle, every day, no SL", (0.0, None, "all", None)), ("F&O: strangle 1%, every day, 100% SL", (0.01, None, "all", 1.0))]:
    curves[name] = sell_sim(*args)[1]
curves["F&O: iron fly 1.5% wings (expiry)"] = fly_sim(0.015, True, risk=0.04)[1]
caps = {k: (100000.0 if k.startswith(("Delivery", "Nifty")) else 500000.0) for k in curves}
# monthly returns
def monthly(curve, cap):
    m = {}; prev = cap
    for d, e in curve: m[(d.year, d.month)] = e
    out = {}; keys = sorted(m)
    for k in keys: out[k] = m[k]/prev - 1; prev = m[k]
    return out
months = sorted({(d.year, d.month) for d in nif})[1:-1]  # full months only
vixm = {}
for d, b in V.items(): vixm.setdefault((d.year, d.month), []).append(b[6][3])
vixm = {k: st.mean(v) for k, v in vixm.items()}; vmed = st.median(vixm[k] for k in months)
nm = monthly(curves["Nifty 50 buy and hold"], 100000.0)
rows = []
for name, c in curves.items():
    m = monthly(c, caps[name]); r = [m.get(k, 0.0) for k in months]
    yrs = {}
    for k in months: yrs.setdefault(k[0] if k < (k[0], 12) or True else k[0], []).append(m.get(k, 0.0))
    yr = {}
    for y in sorted({k[0] for k in months}):
        v = 1.0
        for k in months:
            if k[0] == y: v *= 1 + m.get(k, 0.0)
        yr[y] = v - 1
    q = {}
    for k in months: q.setdefault((k[0], (k[1]-1)//3), []).append(m.get(k, 0.0))
    qr = [eval("*".join("(1+%r)" % x for x in v)) - 1 for v in q.values() if len(v) == 3]
    hi = [m.get(k, 0.0) for k in months if vixm.get(k, 0) > vmed]; lo = [m.get(k, 0.0) for k in months if vixm.get(k, 0) <= vmed]
    up = [m.get(k, 0.0) for k in months if nm.get(k, 0) > 0]; dn = [m.get(k, 0.0) for k in months if nm.get(k, 0) <= 0]
    rows.append(dict(strategy=name, pos_months=sum(x > 0 for x in r)/len(r), pos_quarters=sum(x > 0 for x in qr)/len(qr), worst_month=min(r), best_month=max(r),
                     avg_month=st.mean(r), years=yr, high_vix=st.mean(hi), low_vix=st.mean(lo), nifty_up=st.mean(up), nifty_down=st.mean(dn), n_months=len(r)))
json.dump(rows, open(BT + "/evergreen.json", "w"), default=str)
print("months %d (%s..%s), VIX median %.1f" % (len(months), months[0], months[-1], vmed))
print("%-40s %6s %6s %7s %7s | %-26s | %7s %7s | %7s %7s" % ("strategy", "+mon", "+qtr", "worstM", "avgM", "years", "hiVIX", "loVIX", "NiftyUp", "NiftyDn"))
for r in rows:
    ys = " ".join("%d:%+.0f%%" % (y, 100*v) for y, v in r["years"].items())
    print("%-40s %5.0f%% %5.0f%% %6.1f%% %6.1f%% | %-26s | %6.1f%% %6.1f%% | %6.1f%% %6.1f%%" % (r["strategy"], 100*r["pos_months"], 100*r["pos_quarters"], 100*r["worst_month"], 100*r["avg_month"], ys,
          100*r["high_vix"], 100*r["low_vix"], 100*r["nifty_up"], 100*r["nifty_down"]))
