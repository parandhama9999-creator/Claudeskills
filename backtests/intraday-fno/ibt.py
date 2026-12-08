"""Intraday (MIS) backtester on hourly NSE bars. Long and short, flat by 15:15.
Bars per day: 0=09:15 1=10:15 2=11:15 3=12:15 4=13:15 5=14:15 (exit at its close, 15:15)."""
import datetime as dt, glob, importlib.util, json, os, sys
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SLOTS = ["09:15", "10:15", "11:15", "12:15", "13:15", "14:15", "15:15"]

def load_size(path):
    spec = importlib.util.spec_from_file_location("size", path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def load_intraday(folder, slots=SLOTS):
    out = {}
    for f in glob.glob(os.path.join(folder, "*.json")):
        d = json.load(open(f)); n = os.path.basename(f)[:-5]; days = {}
        for i, t in enumerate(d["t"]):
            o, h, l, c = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
            if None in (o, h, l, c): continue
            ts = dt.datetime.fromtimestamp(t, IST); days.setdefault(ts.date(), {})[ts.strftime("%H:%M")] = (o, h, l, c, d["v"][i] or 0)
        out[n] = {day: [b[s] for s in slots] for day, b in days.items() if all(s in b for s in slots)}
    return out

def load_daily(folder):
    out = {}
    for f in glob.glob(os.path.join(folder, "*.json")):
        d = json.load(open(f)); n = os.path.basename(f)[:-5]; rows = []
        for i, t in enumerate(d["t"]):
            if None in (d["o"][i], d["h"][i], d["l"][i], d["c"][i]): continue
            rows.append((dt.datetime.fromtimestamp(t, IST).date(), d["o"][i], d["h"][i], d["l"][i], d["c"][i], d["v"][i] or 0))
        ctx = {}
        for i in range(60, len(rows)):
            prev = rows[:i]; c = [r[4] for r in prev]
            tr = [max(prev[k][2]-prev[k][3], abs(prev[k][2]-prev[k-1][4]), abs(prev[k][3]-prev[k-1][4])) for k in range(len(prev)-14, len(prev))]
            ctx[rows[i][0]] = dict(pc=c[-1], sma20=sum(c[-20:])/20, sma50=sum(c[-50:])/50, atr=sum(tr)/14,
                                   pdh=prev[-1][2], pdl=prev[-1][3], vol20=sum(r[5] for r in prev[-20:])/20)
        out[n] = ctx
    return out

# ---------------- setups ----------------
# each returns list of dict(side, kind 'stop'|'market', level, start, stop, target, score)
def s_orb(b, x, nx, p):
    """Opening-range breakout: first hour is the range; trade a break of its high (long) / low (short)."""
    o0, h0, l0, c0, _ = b[0]; rng = h0 - l0
    if rng <= 0 or rng > p["max_rng_atr"] * x["atr"] or abs(o0/x["pc"]-1) > p["max_gap"]: return []
    out = []
    mid = (h0 + l0) / 2
    if p["side"] in ("long", "both") and (not p["mkt"] or nx["r0"] > 0) and (not p["trend"] or x["pc"] > x["sma20"]):
        out.append(dict(side=1, kind="stop", level=h0, start=1, stop=mid if p["stop"] == "mid" else l0, tgt_r=p["tgt"], score=c0/x["pc"]-1))
    if p["side"] in ("short", "both") and (not p["mkt"] or nx["r0"] < 0) and (not p["trend"] or x["pc"] < x["sma20"]):
        out.append(dict(side=-1, kind="stop", level=l0, start=1, stop=mid if p["stop"] == "mid" else h0, tgt_r=p["tgt"], score=-(c0/x["pc"]-1)))
    return out

def s_gapfade(b, x, nx, p):
    """Gap reversal: big gap that the first hour starts to reverse; target = yesterday's close."""
    o0, h0, l0, c0, _ = b[0]; g = o0/x["pc"]-1; out = []
    if g <= -p["gap"] and c0 > o0 and (not p["trend"] or x["pc"] > x["sma50"]):
        out.append(dict(side=1, kind="market", level=None, start=1, stop=l0, tgt_px=x["pc"], score=-g))
    if g >= p["gap"] and c0 < o0 and (not p["trend"] or x["pc"] < x["sma50"]):
        out.append(dict(side=-1, kind="market", level=None, start=1, stop=h0, tgt_px=x["pc"], score=g))
    return out

def s_rs(b, x, nx, p):
    """Relative strength at 10:15: market moving, stock moving harder and closing near its first-hour extreme."""
    o0, h0, l0, c0, v0 = b[0]; rng = h0 - l0; r = c0/x["pc"]-1
    if rng <= 0: return []
    pos = (c0 - l0) / rng; out = []
    if nx["r0"] > p["mkt_move"] and r > nx["r0"] + p["excess"] and pos > 0.75:
        out.append(dict(side=1, kind="market", level=None, start=1, stop=l0 if p["stop"] == "low" else (h0+l0)/2, tgt_r=p["tgt"], score=r))
    if p["side"] == "both" and nx["r0"] < -p["mkt_move"] and r < nx["r0"] - p["excess"] and pos < 0.25:
        out.append(dict(side=-1, kind="market", level=None, start=1, stop=h0 if p["stop"] == "low" else (h0+l0)/2, tgt_r=p["tgt"], score=-r))
    return out

STRATS = {"orb": s_orb, "gapfade": s_gapfade, "rs": s_rs}

# ---------------- simulation ----------------
def walk(b, s, slip, last=5):
    """Return (entry_bar, fill, exit, reason) or None. Worst case inside a bar."""
    side = s["side"]; j0 = s["start"]; fill = None
    for j in range(j0, last + 1):
        o, h, l, c, _ = b[j]
        if s["kind"] == "market":
            if j == j0: fill = o; ej = j
        elif fill is None:
            if (side == 1 and h >= s["level"]) or (side == -1 and l <= s["level"]):
                fill = max(o, s["level"]) if side == 1 else min(o, s["level"]); ej = j
            else: continue
        if j == ej:
            fill_s = fill * (1 + side*slip); stop = s["stop"]
            risk = (fill - stop) * side
            if risk <= fill * 0.001: return None
            tgt = s.get("tgt_px") or (fill + side*s["tgt_r"]*risk if s.get("tgt_r") else None)
            if tgt is not None and (tgt - fill) * side <= 0: return None
            s["_tgt"], s["_risk"] = tgt, risk
            if (side == 1 and l <= stop) or (side == -1 and h >= stop): return ej, fill, stop, "stop"
            if tgt is not None and ((side == 1 and c >= tgt) or (side == -1 and c <= tgt)): return ej, fill, tgt, "target"
            continue
        stop, tgt = s["stop"], s["_tgt"]
        if (side == 1 and o <= stop) or (side == -1 and o >= stop): return ej, fill, o, "stop"
        if (side == 1 and l <= stop) or (side == -1 and h >= stop): return ej, fill, stop, "stop"
        if tgt is not None and ((side == 1 and h >= tgt) or (side == -1 and l <= tgt)): return ej, fill, max(o, tgt) if side == 1 else min(o, tgt), "target"
    if fill is None: return None
    return ej, fill, b[last][3], "close"

def run(H, D, idx, size, strat, p, start, end, capital=100000.0, slip=0.0005, risk=0.01, max_trades=3, keep=False):
    eq = capital; curve = []; trades = []
    days = sorted(d for d in idx if start <= d <= end)
    for d in days:
        nb = idx[d]; npc = D["_NSEI"].get(d, {}).get("pc")
        if not npc: continue
        nx = dict(r0=nb[0][3]/npc-1)
        cands = []
        for n, days_ in H.items():
            if n == "_NSEI": continue
            b = days_.get(d); x = D.get(n, {}).get(d)
            if not b or not x: continue
            for s in STRATS[strat](b, x, nx, p):
                r = walk(b, s, slip)
                if r: cands.append((r[0], -s["score"], n, s, r))
        cands.sort(key=lambda c: (c[0], c[1]))
        pnl_day = 0.0
        for ej, _, n, s, (ej, fill, ex, why) in cands[:max_trades]:
            side = s["side"]; rk = s["_risk"]
            qty = int(min(eq*risk/rk, (eq/max_trades)/fill))
            if qty < 1: continue
            ef, xf = fill*(1+side*slip), ex*(1-side*slip)
            bv, sv = (qty*ef, qty*xf) if side == 1 else (qty*xf, qty*ef)
            ch = size.charges(bv, sv, "MIS")["total"]
            pnl = sv - bv - ch; pnl_day += pnl
            trades.append(dict(date=str(d), sym=n, side="long" if side == 1 else "short", entry_time=SLOTS[ej], entry=round(fill, 2), exit=round(ex, 2),
                               reason=why, qty=qty, pnl=round(pnl, 2), r=round(pnl/(qty*rk), 3), charges=round(ch, 2)))
        eq += pnl_day; curve.append((d, eq))
    return trades, curve

def stats(trades, curve, capital=100000.0):
    if not curve: return dict(cagr=0, mdd=0, pf=0, win=0, trades=0, avg_r=0, total=0, sharpe=0)
    v = [capital] + [e for _, e in curve]; yrs = max((curve[-1][0]-curve[0][0]).days, 1)/365.25
    pk = v[0]; mdd = 0
    for x in v: pk = max(pk, x); mdd = max(mdd, 1-x/pk)
    rets = [v[i]/v[i-1]-1 for i in range(1, len(v))]; mu = sum(rets)/len(rets); sd = (sum((r-mu)**2 for r in rets)/len(rets))**.5
    w = [t for t in trades if t["pnl"] > 0]; gl = -sum(t["pnl"] for t in trades if t["pnl"] <= 0)
    return dict(total=v[-1]/capital-1, cagr=(v[-1]/capital)**(1/yrs)-1, mdd=mdd, sharpe=mu/sd*252**.5 if sd else 0,
                pf=sum(t["pnl"] for t in w)/gl if gl else 99, win=len(w)/len(trades) if trades else 0, trades=len(trades),
                avg_r=sum(t["r"] for t in trades)/len(trades) if trades else 0)

GRID = {
 "orb": [dict(side=sd, mkt=m, trend=tr, stop=st, tgt=tg, max_rng_atr=ra, max_gap=0.02)
         for sd in ("long", "short", "both") for m in (True, False) for tr in (True, False) for st in ("mid", "low") for tg in (1.0, 2.0, None) for ra in (0.6, 1.0)],
 "gapfade": [dict(gap=g, trend=tr) for g in (0.01, 0.015, 0.02, 0.03) for tr in (True, False)],
 "rs": [dict(side=sd, mkt_move=mm, excess=ex, stop=st, tgt=tg) for sd in ("long", "both") for mm in (0.002, 0.005) for ex in (0.005, 0.01) for st in ("low", "mid") for tg in (2.0, None)],
}
