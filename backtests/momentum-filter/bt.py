"""Portfolio backtester for daily NSE swing strategies (long only, CNC delivery)."""
import datetime as dt, glob, importlib.util, json, math, os, sys
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DATA = sys.argv[1] if len(sys.argv) > 1 else "data"
SIZE_PY = sys.argv[2] if len(sys.argv) > 2 else "size.py"
spec = importlib.util.spec_from_file_location("size", SIZE_PY); size = importlib.util.module_from_spec(spec); spec.loader.exec_module(size)
SLIP = 0.001  # 0.1 % each side

def load():
    S = {}
    for f in glob.glob(os.path.join(DATA, "*.json")):
        d = json.load(open(f)); n = os.path.basename(f)[:-5]
        rows = {}
        for i, t in enumerate(d["t"]):
            o, h, l, c = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
            if None in (o, h, l, c) or c <= 0: continue
            rows[dt.datetime.fromtimestamp(t, IST).date()] = (o, h, l, c, d["v"][i] or 0)
        S[n] = rows
    return S

def sma(a, n, i): return sum(a[i-n+1:i+1]) / n if i >= n-1 else None
def rsi(c, n, i):
    if i < n: return None
    g = l = 0.0
    for k in range(i-n+1, i+1):
        x = c[k]-c[k-1]; g += max(x, 0); l += max(-x, 0)
    return 100.0 if l == 0 else 100 - 100/(1+g/l)
def atr(h, l, c, n, i):
    if i < n: return None
    return sum(max(h[k]-l[k], abs(h[k]-c[k-1]), abs(l[k]-c[k-1])) for k in range(i-n+1, i+1)) / n

def prep(S):
    idx = S.pop("_NSEI"); days = sorted(idx)
    ic = [idx[d][3] for d in days]
    regime = {d: (i >= 199 and ic[i] > sma(ic, 200, i)) for i, d in enumerate(days)}
    F = {}
    for n, rows in S.items():
        ds = [d for d in days if d in rows]
        if len(ds) < 260: continue
        o = [rows[d][0] for d in ds]; h = [rows[d][1] for d in ds]; l = [rows[d][2] for d in ds]; c = [rows[d][3] for d in ds]
        F[n] = dict(ds=ds, pos={d: i for i, d in enumerate(ds)}, o=o, h=h, l=l, c=c,
                    s200=[sma(c, 200, i) for i in range(len(c))], s50=[sma(c, 50, i) for i in range(len(c))],
                    s20=[sma(c, 20, i) for i in range(len(c))], s5=[sma(c, 5, i) for i in range(len(c))],
                    r2=[rsi(c, 2, i) for i in range(len(c))], atr=[atr(h, l, c, 14, i) for i in range(len(c))],
                    hi=[max(h[max(0,i-p):i]) if i>0 else None for i in range(len(c)) for p in [55]],
                    ret126=[(c[i]/c[i-126]-1) if i >= 126 else None for i in range(len(c))])
    return days, ic, regime, F

def cost(buy_val, sell_val):
    return size.charges(buy_val, sell_val, product="CNC")["total"] + SLIP*(buy_val+sell_val)

def run(days, regime, F, strat, p, start, end, capital=100000.0):
    cash = capital; pos = {}; trades = []; eq = []
    D = [d for d in days if start <= d <= end]
    for di, d in enumerate(D):
        # exits at today's open (decided last close) / stop intraday
        for n in list(pos):
            f = F[n]; i = f["pos"].get(d)
            if i is None: continue
            P = pos[n]; px = None
            if P.get("exit_next"): px = f["o"][i]
            elif f["l"][i] <= P["stop"]: px = min(f["o"][i], P["stop"])
            if px is not None:
                bv, sv = P["qty"]*P["entry"], P["qty"]*px
                pnl = sv - bv - cost(bv, sv); cash += sv - (cost(bv, sv) - P["paid"]) 
                trades.append(dict(sym=n, entry_date=P["date"], exit_date=d, entry=P["entry"], exit=px, qty=P["qty"], pnl=pnl, ret=pnl/bv))
                del pos[n]
        # entries at today's open from yesterday's signals
        for n, w in getattr(run, "pending", []):
            if n in pos or len(pos) >= p["slots"]: continue
            f = F[n]; i = f["pos"].get(d)
            if i is None: continue
            px = f["o"][i]; stop = px - p["stop_atr"]*f["atr"][i-1]
            eqv = cash + sum(Q["qty"]*F[m]["c"][F[m]["pos"].get(d, F[m]["pos"][Q["last"]])] for m, Q in pos.items())
            alloc = min(eqv/p["slots"], cash)
            risk_qty = int(eqv*p["risk"]/max(px-stop, 1e-9))
            qty = min(int(alloc/(px*1.003)), risk_qty)
            if qty < 1: continue
            paid = SLIP*px*qty + size.charges(px*qty, 0, product="CNC")["total"]
            cash -= px*qty + paid
            pos[n] = dict(qty=qty, entry=px, stop=stop, date=d, paid=paid, bars=0, last=d, peak=px)
        run.pending = []
        # end of day: update, decide exits and new signals
        for n, P in pos.items():
            f = F[n]; i = f["pos"].get(d)
            if i is None: continue
            P["last"] = d; P["bars"] += 1; P["peak"] = max(P["peak"], f["h"][i])
            if strat["exit"](f, i, P, p, regime.get(d)): P["exit_next"] = True
            if "trail" in p: P["stop"] = max(P["stop"], P["peak"] - p["trail"]*f["atr"][i])
        if di < len(D)-1:
            cands = []
            for n, f in F.items():
                i = f["pos"].get(d)
                if i is None or i < 200 or n in pos: continue
                sc = strat["entry"](f, i, p, regime.get(d))
                if sc is not None: cands.append((sc, n))
            cands.sort(reverse=True); run.pending = [(n, s) for s, n in cands[:p["slots"]]]
        mv = sum(Q["qty"]*F[m]["c"][F[m]["pos"][Q["last"]]] for m, Q in pos.items())
        eq.append((d, cash + mv))
    run.pending = []
    return trades, eq

def stats(trades, eq, capital=100000.0):
    if not eq: return {}
    v = [e for _, e in eq]; yrs = (eq[-1][0]-eq[0][0]).days/365.25
    peak = v[0]; mdd = 0
    for x in v: peak = max(peak, x); mdd = max(mdd, 1-x/peak)
    rets = [v[i]/v[i-1]-1 for i in range(1, len(v))]
    mu = sum(rets)/len(rets); sd = (sum((r-mu)**2 for r in rets)/len(rets))**0.5
    wins = [t for t in trades if t["pnl"] > 0]; loss = [t for t in trades if t["pnl"] <= 0]
    gp = sum(t["pnl"] for t in wins); gl = -sum(t["pnl"] for t in loss)
    return dict(final=v[-1], total=v[-1]/capital-1, cagr=(v[-1]/capital)**(1/yrs)-1 if yrs>0 else 0, mdd=mdd,
                sharpe=mu/sd*252**0.5 if sd else 0, trades=len(trades), win=len(wins)/len(trades) if trades else 0,
                pf=gp/gl if gl else float("inf"), avg_win=gp/len(wins) if wins else 0, avg_loss=-gl/len(loss) if loss else 0,
                worst=min((t["ret"] for t in trades), default=0))

# ---------------- strategies ----------------
STRATS = {
 "pullback": dict(  # buy oversold dips inside an uptrend, sell into the bounce
   entry=lambda f,i,p,reg: (-f["r2"][i]) if reg and f["c"][i] > f["s200"][i] and f["r2"][i] < p["rsi"] else None,
   exit=lambda f,i,P,p,reg: f["c"][i] > f["s5"][i] or P["bars"] >= p["max_bars"]),
 "breakout": dict(  # new 55-day high in an uptrend, ride with an ATR trailing stop
   entry=lambda f,i,p,reg: f["ret126"][i] if reg and f["c"][i] > f["hi"][i] and f["s50"][i] > f["s200"][i] else None,
   exit=lambda f,i,P,p,reg: f["c"][i] < f["s50"][i]),
 "momentum": dict(  # strongest 6-month movers above trend, hold while above the 50-day
   entry=lambda f,i,p,reg: f["ret126"][i] if reg and f["ret126"][i] and f["ret126"][i] > p["min_mom"] and f["c"][i] > f["s50"][i] > f["s200"][i] and f["c"][i] > f["s20"][i] else None,
   exit=lambda f,i,P,p,reg: f["c"][i] < f["s50"][i] or not reg),
}
GRID = {
 "pullback": [dict(rsi=r, max_bars=b, stop_atr=s, slots=k, risk=0.01) for r in (5, 10) for b in (5, 10) for s in (2.0, 3.0) for k in (5, 8)],
 "breakout": [dict(stop_atr=s, trail=t, slots=k, risk=0.01) for s in (2.0, 3.0) for t in (3.0, 4.0) for k in (5, 8)],
 "momentum": [dict(min_mom=m, stop_atr=s, trail=s, slots=k, risk=0.015) for m in (0.15, 0.30) for s in (3.0, 4.0) for k in (5, 8)],
}
