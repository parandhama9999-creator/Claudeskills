"""Order-flow PROXY strategies on hourly NSE stock bars (no bid/ask data is free, so 'delta' is estimated from
where each bar closes in its range x its volume). Intraday MIS, long and short, flat by 15:15."""
import datetime as dt, glob, json, os, sys, statistics as st
exec(open(sys.argv[1]).read())            # ibt.py: load_intraday, load_daily, load_size, walk, stats
H = load_intraday(sys.argv[2]); D = load_daily(sys.argv[3]); size = load_size(sys.argv[4])
IST_ = IST
# true daily volume, to fill the 09:15 bar's missing volume
DV = {}
for f in glob.glob(os.path.join(sys.argv[3], "*.json")):
    d = json.load(open(f)); n = os.path.basename(f)[:-5]
    DV[n] = {dt.datetime.fromtimestamp(t, IST_).date(): (v or 0) for t, v in zip(d["t"], d["v"])}

def prep(n):
    days = sorted(H[n]); out = {}; prev = None; hist = []
    for d in days:
        b = [list(x) for x in H[n][d]]
        dv = DV.get(n, {}).get(d, 0); rest = sum(x[4] for x in b[1:])
        if b[0][4] == 0: b[0][4] = max(dv - rest, 0)
        tp = [(x[1]+x[2]+x[3])/3 for x in b]; cv = 0; cpv = 0; vwap = []; cd = 0; delta = []
        for x, t in zip(b, tp):
            cv += x[4]; cpv += x[4]*t; vwap.append(cpv/cv if cv else t)
            rng = x[1]-x[2]; clv = ((x[3]-x[2])-(x[1]-x[3]))/rng if rng > 0 else 0.0
            cd += clv*x[4]; delta.append(cd)
        # volume profile of the day: spread each bar's volume evenly over its range in 0.1% buckets
        prof = {}
        for x in b:
            lo, hi = x[2], x[1]; step = max(lo*0.001, 0.05); k = int(lo/step); kh = int(hi/step); nb = kh-k+1
            for q in range(k, kh+1): prof[q*step] = prof.get(q*step, 0) + x[4]/nb
        lv = sorted(prof); tot = sum(prof.values()); poc = max(lv, key=lambda p: prof[p])
        i0 = lv.index(poc); lo_i = hi_i = i0; acc = prof[poc]
        while acc < 0.7*tot and (lo_i > 0 or hi_i < len(lv)-1):
            up = prof[lv[hi_i+1]] if hi_i < len(lv)-1 else -1; dn = prof[lv[lo_i-1]] if lo_i > 0 else -1
            if up >= dn: hi_i += 1; acc += up
            else: lo_i -= 1; acc += dn
        vol_slot = [x[4] for x in b]
        out[d] = dict(b=[tuple(x) for x in b], vwap=vwap, cdelta=delta, prev=prev,
                      slot_avg=[st.mean(h[j] for h in hist[-20:]) for j in range(7)] if len(hist) >= 10 else None,
                      bar_avg=st.mean(sum(h[1:6]) / 5 for h in hist[-20:]) if len(hist) >= 10 else None)
        prev = dict(poc=poc, vah=lv[hi_i], val=lv[lo_i], high=max(x[1] for x in b), low=min(x[2] for x in b), close=b[6][3])
        hist.append(vol_slot)
    return out
P = {n: prep(n) for n in H if n != "_NSEI"}

def first(j_from, j_to, cond):
    for j in range(j_from, j_to+1):
        r = cond(j)
        if r: return j, r
    return None

def s_vwap(c, x, p):
    """VWAP pullback with estimated delta: trend side of VWAP, bar dips to VWAP and closes back on the trend side."""
    b, vw, cd = c["b"], c["vwap"], c["cdelta"]
    def cond(j):
        if b[j][3] > vw[j] and cd[j] > 0 and b[j][2] <= vw[j]*(1+p["touch"]) and b[j][3] > b[j][0]: return 1
        if p["short"] and b[j][3] < vw[j] and cd[j] < 0 and b[j][1] >= vw[j]*(1-p["touch"]) and b[j][3] < b[j][0]: return -1
    r = first(1, 4, cond)
    if not r: return []
    j, side = r; stop = (min(b[j][2], vw[j]) * (1-p["buf"])) if side == 1 else (max(b[j][1], vw[j]) * (1+p["buf"]))
    return [dict(side=side, kind="market", level=None, start=j+1, stop=stop, tgt_r=p["tgt"], score=abs(cd[j])/max(1, sum(v[4] for v in b[:j+1])))]

def s_va80(c, x, p):
    """80% rule: open outside yesterday's value area, an hourly close back inside -> target the other edge."""
    b, pv = c["b"], c["prev"]
    if not pv: return []
    o = b[0][0]
    if pv["val"] <= o <= pv["vah"]: return []
    side = 1 if o < pv["val"] else -1
    if side == -1 and not p["short"]: return []
    def cond(j):
        return (side == 1 and pv["val"] < b[j][3] < pv["vah"]) or (side == -1 and pv["val"] < b[j][3] < pv["vah"])
    r = first(0, 3, cond)
    if not r: return []
    j = r[0]; lo = min(v[2] for v in b[:j+1]); hi = max(v[1] for v in b[:j+1])
    stop = lo*(1-p["buf"]) if side == 1 else hi*(1+p["buf"]); tgt = pv["vah"] if side == 1 else pv["val"]
    return [dict(side=side, kind="market", level=None, start=j+1, stop=stop, tgt_px=tgt, score=1.0)]

def s_absorb(c, x, p):
    """Absorption proxy: break of yesterday's low (high) on heavy volume that closes back above (below) it."""
    b, pv, ba = c["b"], c["prev"], c["bar_avg"]
    if not pv or not ba: return []
    def cond(j):
        v = b[j][4]
        if v < p["vmult"]*ba: return None
        if b[j][2] < pv["low"] < b[j][3] and (b[j][3]-b[j][2]) > 0 and (b[j][3]-b[j][2])/(b[j][1]-b[j][2]) > 0.6: return 1
        if p["short"] and b[j][3] < pv["high"] < b[j][1] and (b[j][1]-b[j][3])/(b[j][1]-b[j][2]) > 0.6: return -1
    r = first(1, 4, cond)
    if not r: return []
    j, side = r; stop = b[j][2]*(1-p["buf"]) if side == 1 else b[j][1]*(1+p["buf"])
    return [dict(side=side, kind="market", level=None, start=j+1, stop=stop, tgt_r=p["tgt"], score=b[j][4]/ba)]

def s_orbvol(c, x, p):
    """First-hour range breakout, only when the breakout bar's volume beats that hour's 20-day average."""
    b, sa = c["b"], c["slot_avg"]
    if not sa: return []
    h0, l0 = b[0][1], b[0][2]
    def cond(j):
        if b[j][4] < p["vmult"]*sa[j]: return None
        if b[j][3] > h0: return 1
        if p["short"] and b[j][3] < l0: return -1
    r = first(1, 4, cond)
    if not r: return []
    j, side = r; stop = (h0+l0)/2
    if (side == 1 and stop >= b[j][3]) or (side == -1 and stop <= b[j][3]): return []
    return [dict(side=side, kind="market", level=None, start=j+1, stop=stop, tgt_r=p["tgt"], score=b[j][4]/sa[j])]

OF = {"VWAP pullback + delta": s_vwap, "Value area 80% rule": s_va80, "Absorption at yesterday's high/low": s_absorb, "Opening range + volume": s_orbvol}
GRIDS = {
 "VWAP pullback + delta": [dict(touch=t, buf=bf, tgt=tg, short=sh) for t in (0.0, 0.002) for bf in (0.0, 0.002) for tg in (1.5, 3.0, None) for sh in (True, False)],
 "Value area 80% rule": [dict(buf=bf, short=sh) for bf in (0.0, 0.002, 0.005) for sh in (True, False)],
 "Absorption at yesterday's high/low": [dict(vmult=vm, buf=bf, tgt=tg, short=sh) for vm in (1.5, 2.0) for bf in (0.0, 0.002) for tg in (1.5, 3.0, None) for sh in (True, False)],
 "Opening range + volume": [dict(vmult=vm, tgt=tg, short=sh) for vm in (1.0, 1.5, 2.0) for tg in (1.5, 3.0, None) for sh in (True, False)],
}

def run_of(fn, p, start, end, capital=500000.0, slip=0.0005, risk=0.01, max_trades=3):
    eq = capital; curve = []; trades = []
    days = sorted(d for d in H["_NSEI"] if start <= d <= end)
    for d in days:
        cands = []
        for n, pp in P.items():
            c = pp.get(d)
            if not c: continue
            for s in fn(c, None, p):
                if s["start"] > 5: continue
                r = walk(list(c["b"]), s, slip)
                if r: cands.append((r[0], -s["score"], n, s, r))
        cands.sort(key=lambda z: (z[0], z[1])); pnl_day = 0.0
        for _, _, n, s, (ej, fill, ex, why) in cands[:max_trades]:
            side = s["side"]; rk = s["_risk"]; qty = int(min(eq*risk/rk, (eq/max_trades)/fill))
            if qty < 1: continue
            ef, xf = fill*(1+side*slip), ex*(1-side*slip)
            bv, sv = (qty*ef, qty*xf) if side == 1 else (qty*xf, qty*ef)
            pnl = sv - bv - size.charges(bv, sv, "MIS")["total"]; pnl_day += pnl
            trades.append(dict(date=str(d), sym=n, side=side, pnl=pnl, r=pnl/(qty*rk)))
        eq += pnl_day; curve.append((d, eq))
    return trades, curve

TR = (dt.date(2023, 12, 1), dt.date(2025, 12, 7)); TE = (dt.date(2025, 12, 8), dt.date(2026, 12, 31)); AL = (TR[0], TE[1])
f = lambda s: "%6.1f%%/%5.1f%% PF %4.2f win %3.0f%% n=%4d" % (100*s["cagr"], 100*s["mdd"], min(s["pf"], 99), 100*s["win"], s["trades"])
res = {}
for name, fn in OF.items():
    rr = []
    for p in GRIDS[name]:
        t, c = run_of(fn, p, *TR); s = stats(t, c, 500000.0)
        if s["trades"] >= 60: rr.append((s["cagr"]/max(s["mdd"], 0.03), p, s))
    rr.sort(key=lambda r: -r[0]); sc, p, s = rr[0]
    te = stats(*run_of(fn, p, *TE), 500000.0); at, ac = run_of(fn, p, *AL); al = stats(at, ac, 500000.0)
    yr = {}
    for t in at: yr[t["date"][:4]] = yr.get(t["date"][:4], 0) + t["pnl"]
    allc = sorted(r[2]["cagr"] for r in rr)
    print("== %s (%d settings; tuning-years result of every setting: best %.1f%%, median %.1f%%)\n   chosen %s\n   tuning %s | unseen %s | 3 yrs %s\n   profit by year (Rs): %s" % (
        name, len(rr), 100*allc[-1], 100*allc[len(allc)//2], p, f(s), f(te), f(al), "  ".join("%s:%+.0f" % (y, v) for y, v in sorted(yr.items()))))
    res[name] = dict(params=p, train=s, test=te, all=al, years=yr, grid=[dict(p=q, train=x) for _, q, x in rr])
json.dump(res, open(sys.argv[5], "w"), default=str)
