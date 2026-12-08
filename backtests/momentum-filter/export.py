"""Export backtest results as JSON files ({rows, meta}) for the report page.
Usage: python3 export.py DATA_DIR SIZE_PY BT_PY RESULTS_JSON OUT_DIR"""
import datetime as dt, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
data_dir, size_py, bt_py, res_path, out = sys.argv[1:6]
sys.argv = [sys.argv[0], data_dir, size_py]
exec(open(bt_py).read())
S = load(); days, ic, regime, F = prep(S)
R = json.load(open(res_path))
code = lambda f: dict(label=f, value=open(os.path.join(HERE, f)).read(), type="code", lang="python")
META = [code("bt.py"), code("bt2.py"), code("runbt.py"), code("export.py"),
        dict(label="Input", value="Yahoo Finance daily OHLC (.NS) for the current Nifty 100 list from NSE, plus ^NSEI; charges from india-budget/size.py (CNC) + 0.1% slippage per side"),
        dict(label="Made", value=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))]
def dump(name, rows): json.dump({"rows": rows, "meta": META}, open(os.path.join(out, name), "w"))
r4 = lambda x: None if x is None else round(float(x), 4)
NAMES = {"rotation": "Momentum + market filter (chosen)", "index_trend": "Nifty trend filter", "momentum": "Momentum, daily exits",
         "breakout": "55-day breakout", "pullback": "Oversold pullback (RSI-2)"}
# equity
rot = R["strats"]["rotation"]; eq = rot["equity"]
idx = {d: c for d, c in zip(days, ic)}; base = idx[dt.date.fromisoformat(eq[0][0])]
dump("equity.json", [dict(date=d, strategy=v, nifty=round(100000*idx[dt.date.fromisoformat(d)]/base), filter_on=1 if regime.get(dt.date.fromisoformat(d)) else 0) for d, v in eq])
# summary
rows = []
for k in ["rotation", "index_trend", "momentum", "breakout", "pullback"]:
    s = R["strats"][k]
    for per in ("train", "test", "all"):
        x = s[per]; rows.append(dict(strategy=NAMES[k], period=per, cagr=r4(x["cagr"]), max_drawdown=r4(x["mdd"]),
                                     profit_factor=r4(min(x["pf"], 99)), win_rate=r4(x["win"]), trades=x["trades"]))
for per in ("train", "test", "all"):
    b = R["bench"][per]; rows.append(dict(strategy="Nifty 50 buy and hold", period=per, cagr=r4(b["cagr"]), max_drawdown=r4(b["mdd"]), profit_factor=None, win_rate=None, trades=None))
dump("summary.json", rows)
# robustness grid for the chosen family
exec(open(os.path.join(HERE, "bt2.py")).read().split("FAM =")[0].split("exec(open(sys.argv[3]).read())", 1)[1])
g = []
for p in [dict(lb=lb, top=t, regime=rg) for lb in (63, 126, 252) for t in (5, 10) for rg in (True, False)]:
    row = dict(setting="%d-day momentum, top %d, filter %s" % (p["lb"], p["top"], "on" if p["regime"] else "off"), lookback=p["lb"], top=p["top"], market_filter="on" if p["regime"] else "off")
    for per, (a, b) in dict(train=TR, test=TE, all=ALL).items():
        s = stats(*rotation(p, a, b)); row[per + "_cagr"] = r4(s["cagr"]); row[per + "_max_drawdown"] = r4(s["mdd"])
    g.append(row)
dump("settings.json", g)
# trades
dump("trades.json", [dict(symbol=t["sym"], entry_date=t["entry_date"], exit_date=t["exit_date"], entry=round(t["entry"], 2), exit=round(t["exit"], 2),
                          qty=t["qty"], pnl=round(t["pnl"]), ret=r4(t["ret"])) for t in rot["trades"]])
# current picks
d = days[-1]; picks = []
for n, f in F.items():
    j = f["pos"].get(d)
    if j is None or j < 273: continue
    m = f["c"][j-21]/f["c"][j-273]-1
    if f["s200"][j] and f["c"][j] > f["s200"][j] and m > 0: picks.append((m, n, f["c"][j]))
picks.sort(reverse=True)
dump("picks.json", [dict(rank=i+1, symbol=n, momentum_12_1=r4(m), close=round(c, 2), as_of=str(d), nifty_close=round(ic[-1]), nifty_200dma=round(sma(ic, 200, len(ic)-1)),
                         filter_on=1 if regime[d] else 0) for i, (m, n, c) in enumerate(picks[:10])])
print("exported", os.listdir(out))
