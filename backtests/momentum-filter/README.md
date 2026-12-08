# Nifty 100 momentum with a market filter (backtest)

Daily-bar backtest of five long-only NSE strategies over 8 Dec 2023 – 4 Dec 2026, tuned on the first two years and tested on the last (unseen) year. Costs: `india-budget/size.py` delivery (CNC) charges + 0.1% slippage per side.

**Chosen rule:** on the first trading day of each month, if the Nifty 50 is above its 200-day average, hold the top 10 Nifty 100 stocks by 12-month return (skipping the latest month) that are above their own 200-day average; otherwise hold cash.

| | Per year, 3 yrs | Worst fall, 3 yrs | Last 12 months (unseen) | Worst fall, last 12 months |
|---|---|---|---|---|
| Strategy | 16.5% | 14.0% | -4.4% | 5.7% |
| Nifty 50 | 7.0% | 15.8% | -1.0% | 15.6% |

Caveats: two of the three years are in-sample; today's Nifty 100 list causes survivorship bias; tax, dividends and DP charges are not included; only 64 trades. Education only, not financial advice.

## Re-run
```
python3 fetch.py nifty100.csv data/          # 5y daily from Yahoo (needs network access to Yahoo and NSE)
python3 runbt.py data ../../.claude/skills/india-budget/size.py bt.py results.json
python3 bt2.py   data ../../.claude/skills/india-budget/size.py bt.py results.json
python3 export.py data ../../.claude/skills/india-budget/size.py bt.py results.json report/
```
