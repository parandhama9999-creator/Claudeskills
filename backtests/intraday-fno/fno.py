"""Intraday Nifty F&O backtester on hourly bars. Option prices are SIMULATED with Black-Scholes using India VIX.
Strategies: A) breakout + bought ATM option, B) hedged option selling (iron fly), C) futures + protective option."""
import datetime as dt, math
R = 0.065
SESSION_H = 6.25

def lot_size(d):  # Nifty lot history (assumption): 50 -> 25 (Apr 2024) -> 75 (Dec 2024) -> 65 (Dec 2025)
    if d < dt.date(2024, 4, 26): return 50
    if d < dt.date(2024, 12, 26): return 25
    if d < dt.date(2025, 12, 30): return 75
    return 65

def expiry(d):  # weekly expiry: Thursday until Aug 2025, Tuesday from Sep 2025 (holidays ignored)
    wd = 3 if d < dt.date(2025, 9, 1) else 1
    return d + dt.timedelta(days=(wd - d.weekday()) % 7)

def T_years(d, hours_elapsed):
    """Trading-time to expiry: remaining session hours today + full sessions to expiry, over 252 sessions a year.
    Calibrated against real NSE bhavcopy open/close straddles (fits much better than calendar time)."""
    exp = expiry(d)
    days_after = sum(1 for k in range(1, (exp - d).days + 1) if (d + dt.timedelta(k)).weekday() < 5)
    return max((SESSION_H - hours_elapsed) + SESSION_H * days_after, 0.05) / (252 * SESSION_H)

N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def bs(S, K, T, iv, cp):
    if T <= 0 or iv <= 0: return max(0.0, (S-K) if cp == "C" else (K-S))
    v = iv * math.sqrt(T); d1 = (math.log(S/K) + (R + iv*iv/2)*T) / v; d2 = d1 - v
    return S*N(d1) - K*math.exp(-R*T)*N(d2) if cp == "C" else K*math.exp(-R*T)*N(-d2) - S*N(-d1)

def iv_at(vix, S, K, cp):  # VIX as ATM IV, mild skew: OTM puts richer, OTM calls slightly cheaper
    m = math.log(K/S)
    adj = (1 - 3.0*m) if cp == "P" else (1 + 0.5*m)
    return max(0.05, vix/100 * adj)

def price(S, K, d, h, vix, cp): return bs(S, K, T_years(d, h), iv_at(vix, S, K, cp), cp)
def atm(S, step=50): return round(S/step)*step

# ---- costs (current published rates, applied to all years) ----
def opt_cost(prem_buy, prem_sell):   # rupee turnover of option premium for a round trip leg
    brk = 20.0*((prem_buy > 0) + (prem_sell > 0)); stt = 0.001*prem_sell; exch = 0.0003503*(prem_buy+prem_sell)
    sebi = 1e-6*(prem_buy+prem_sell); stamp = 0.00003*prem_buy; gst = 0.18*(brk+exch+sebi)
    return brk+stt+exch+sebi+stamp+gst
def fut_cost(buy_val, sell_val):
    brk = 20.0*2; stt = 0.0002*sell_val; exch = 0.0000173*(buy_val+sell_val); sebi = 1e-6*(buy_val+sell_val); stamp = 0.00002*buy_val
    return brk+stt+exch+sebi+stamp+0.18*(brk+exch+sebi)
def oslip(p): return max(0.5, 0.005*p)   # per side, rupees per unit
FSLIP = 0.0001

# bar j closes j+1 hours after 09:15; open of bar j is j hours after
def hours_at_close(j): return j + 1

def legs_value(legs, S, d, h, vix):  # legs: list of (qty_sign, K, cp); per unit
    return sum(q * price(S, K, d, h, vix, cp) for q, K, cp in legs)

def worst_in_bar(legs, fut, bar, d, h, vix_hi):
    """Worst position value inside an hourly bar: evaluate at the bar's spot high and low, with VIX at its high."""
    o, hi, lo, c, _ = bar
    vals = [legs_value(legs, s, d, h, vix_hi) + fut*s for s in (hi, lo)]
    return min(vals)

def day_signal(nb, p):
    """First-hour range breakout on Nifty: first bar j>=1 whose close is beyond the range -> (j, side)."""
    h0, l0 = nb[0][1], nb[0][2]
    for j in range(1, p.get("last_entry", 4) + 1):
        c = nb[j][3]
        if c > h0 * (1 + p.get("buf", 0)): return j, 1
        if c < l0 * (1 - p.get("buf", 0)): return j, -1
    return None

def run(nifty, vix, strat, p, start, end, capital=500000.0):
    eq = capital; curve = []; trades = []
    for d in sorted(x for x in nifty if start <= x <= end):
        nb = nifty[d]; vb = vix.get(d)
        if not vb: continue
        L = lot_size(d); pnl = None; info = {}
        if strat in ("buy", "futhedge"):
            sig = day_signal(nb, p)
            if not sig: curve.append((d, eq)); continue
            j, side = sig; S0 = nb[j][3]; h0 = hours_at_close(j); v0 = vb[j][3]
            K = atm(S0) + (0 if strat == "buy" or p.get("prot_otm", 0) == 0 else -side*round(S0*p["prot_otm"]/50)*50)
            cp_buy = ("C" if side == 1 else "P") if strat == "buy" else ("P" if side == 1 else "C")
            legs = [(1, K, cp_buy)]; fut = side if strat == "futhedge" else 0
            e_opt = price(S0, K, d, h0, v0, cp_buy); entry_val = e_opt + fut*S0
            if strat == "buy":
                lots = int(min(eq*p["risk"] / (e_opt*p["stop"]*L), eq*0.25/(e_opt*L)))
            else:
                margin = S0*L*0.12*0.6  # hedged futures margin ~60% of unhedged SPAN+exposure (assumption)
                lots = int(min(eq*0.8/margin, eq*p["risk"]/max(L*(abs(S0-K)+e_opt), 1)))
            if lots < 1: curve.append((d, eq)); continue
            stop_val = entry_val - e_opt*p["stop"] if strat == "buy" else None
            tgt_val = entry_val + e_opt*p["tgt"] if (strat == "buy" and p.get("tgt")) else None
            exit_val, why, xj = None, "close", 5
            for k in range(j+1, 6):
                hk = hours_at_close(k); vk = vb[k][1]
                if stop_val is not None and worst_in_bar(legs, fut, nb[k], d, hk, vk) <= stop_val: exit_val, why, xj = stop_val, "stop", k; break
                if strat == "futhedge" and p.get("fstop"):
                    if (side == 1 and nb[k][2] <= nb[0][2]) or (side == -1 and nb[k][1] >= nb[0][1]):
                        lvl = nb[0][2] if side == 1 else nb[0][1]; exit_val, why, xj = legs_value(legs, lvl, d, hk, vb[k][3]) + fut*lvl, "stop", k; break
                if tgt_val is not None:
                    best = max(legs_value(legs, s, d, hk, vb[k][3]) for s in (nb[k][1], nb[k][2]))
                    if best >= tgt_val: exit_val, why, xj = tgt_val, "target", k; break
            if exit_val is None: S5 = nb[5][3]; exit_val = legs_value(legs, S5, d, hours_at_close(5), vb[5][3]) + fut*S5
            units = lots*L
            x_opt = exit_val - (fut*(nb[xj][3] if why == "close" else (nb[0][2] if side == 1 else nb[0][1])) if fut else 0)
            gross = (exit_val - entry_val) * units
            cost = opt_cost(e_opt*units, max(x_opt, 0.05)*units) + 2*oslip(e_opt)*units
            if fut: cost += fut_cost(S0*units, S0*units) + 2*FSLIP*S0*units
            pnl = gross - cost
            info = dict(side="up" if side == 1 else "down", entry_time="%02d:15" % (10+j), strike=K, opt=cp_buy, entry_prem=round(e_opt, 1), lots=lots, lot=L, reason=why)
        elif strat == "sell":
            if p.get("expiry_only") and d != expiry(d): curve.append((d, eq)); continue
            S0 = nb[0][0]; v0 = vb[0][0]; h0 = 0.0
            K = atm(S0); W = max(50, round(S0*p["wing"]/50)*50)
            legs = [(-1, K, "C"), (-1, K, "P"), (1, K+W, "C"), (1, K-W, "P")]
            ev = legs_value(legs, S0, d, h0, v0); credit = -ev
            maxloss = W - credit
            if credit <= 0 or maxloss <= 0: curve.append((d, eq)); continue
            lots = int(min(eq*0.8/(W*L*1.1), eq*p["risk"]/(maxloss*L)))
            if lots < 1: curve.append((d, eq)); continue
            stop_val = ev - credit*p["sl"] if p.get("sl") else None
            exit_val, why = None, "close"
            for k in range(0, 6):
                hk = hours_at_close(k); vk = vb[k][1]
                if stop_val is not None and worst_in_bar(legs, 0, nb[k], d, hk, vk) <= stop_val: exit_val, why = stop_val, "stop"; break
            if exit_val is None: exit_val = legs_value(legs, nb[5][3], d, hours_at_close(5), vb[5][3])
            units = lots*L
            prem_in = sum(price(S0, k_, d, h0, v0, cp) for q, k_, cp in legs if q < 0)*units
            prem_out = sum(price(S0, k_, d, h0, v0, cp) for q, k_, cp in legs if q > 0)*units
            gross = (exit_val - ev)*units
            cost = opt_cost(prem_out, prem_in) * 2 + sum(2*oslip(price(S0, k_, d, h0, v0, cp)) for q, k_, cp in legs)*units
            pnl = gross - cost
            info = dict(strike=K, wing=W, credit=round(credit, 1), lots=lots, lot=L, reason=why)
        eq += pnl; curve.append((d, eq))
        trades.append(dict(date=str(d), pnl=round(pnl), ret=pnl/(eq-pnl), **info))
    return trades, curve

GRID = {
 "buy": [dict(stop=s, tgt=t, risk=r, buf=b) for s in (0.3, 0.5) for t in (0.5, 1.0, None) for r in (0.01, 0.02) for b in (0.0, 0.001)],
 "sell": [dict(wing=w, sl=sl, risk=r, expiry_only=e) for w in (0.01, 0.015, 0.02) for sl in (0.5, 1.0, None) for r in (0.02,) for e in (False, True)],
 "futhedge": [dict(prot_otm=po, fstop=fs, risk=r, stop=0, buf=b) for po in (0.0, 0.005, 0.01) for fs in (True, False) for r in (0.01, 0.02) for b in (0.0, 0.001)],
}
