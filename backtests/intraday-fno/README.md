# Intraday stock and Nifty F&O backtests (Dec 2023 – Dec 2026)

Pure intraday: every position is opened and closed the same day. ₹1 lakh (stocks) and ₹5 lakh (F&O) starting capital.
Tuned on Dec 2023 – Dec 2025, tested on Dec 2025 – Dec 2026 (unseen). Education only, not financial advice.

## Results

| Strategy | Data | 3 yrs per year | Worst fall | Unseen year | Verdict |
|---|---|---|---|---|---|
| Stock ORB, gap reversal, relative strength (MIS, Nifty 100) | real hourly prices | all negative | 20–35% | all negative | Costs eat the edge |
| Nifty breakout + bought ATM option | simulated option prices | negative | 24%+ | negative | Loses in every setting |
| Nifty futures + protective option | simulated option prices | about −4% | 8–12% | about −3% | Loses |
| **Expiry-day iron fly, 1.5% wings, 4% risk/day** | **real NSE option prices** | **21.4%** | **8.4%** | **40.3%** | **Best found** |
| Expiry-day iron fly, 1.0% wings, 2% risk/day | real NSE option prices | 6.5% | 12.0% | 12.7% | Positive, weaker |

The iron fly: on each weekly expiry day at 09:15, sell the ATM Nifty call and put, buy a call and a put about 1.5% away, close everything at 15:30. Lots sized so the most the position can lose in a day (wing width − credit) is 4% of capital. It still lost on 58 of 153 expiry days, and its worst day was −₹32,484.

Slippage check (real prices, 1.5% wings): 2× slippage → 17.0% a year, 3× → 12.4% a year.

## How option prices were checked
- Simulated prices use Black-Scholes with India VIX and trading-time decay. Against 45 days of real NSE prices, the at-the-money straddle's closing price was off by 22 points on average. Pricing time on a 24-hour clock was off by 34 points and got time decay badly wrong.
- The iron fly was replayed on real NSE daily F&O price files (`bhav_exp.py`): real 09:15 open and close of every leg on all 154 expiry days.

## Not modelled
Fills worse than the opening print, a stop-loss inside the day (the replay can't tell the order of the day's highs and lows, so the trade is held to the close), extra expiry-day margin (SEBI ELM), taxes, and holiday-shifted expiries. SEBI found about 9 in 10 individual F&O traders lost money in FY2024-25.

## Short straddle and strangle, with and without stop-loss (real NSE prices, all 725 days)

`bhav_all.py` downloads NSE's daily F&O price files. `sellgrid.py` sells at the real 09:15 open and buys back at the real close, or at a per-leg stop: a leg is closed if its own day high reaches entry × (1 + stop). Every combination trades the same number of lots, set by naked-straddle margin (12% of contract value, 14% on expiry days, 80% of capital). 64 combinations: straddle or 1/1.5/2% strangle × naked or 1.5% wings × every day or expiry only × no stop or 25/50/100% per-leg stop. Full results in `sellgrid_results.json`.

| Combination | 3 yrs per year / worst fall | Unseen year | With 2× slippage and stops filled 5% worse | Worst day |
|---|---|---|---|---|
| **Straddle, expiry days only, 50% per-leg stop** | **21.0% / 5.6%** | **39.8%** | **14.6% / 11.8%** | −₹19,886 |
| Strangle 1.5%, expiry days only, no stop | 6.3% / 3.4% | 8.6% | 4.7% / 2.1% | −₹21,080 |
| Strangle 2%, expiry days only, no stop | 3.3% / 0.4% | 5.6% | 1.3% / 1.1% | −₹2,404 |
| Strangle 1%, every day, 100% stop | 30.5% / 9.6% | 39.0% | 2.2% / 18.3% | −₹24,972 |
| Straddle, every day, 100% stop | 89.5% / 17.2% | 197.7% | 24.1% / 29.2% | −₹1,49,689 |
| Straddle, every day, no stop | 70.6% / 28.0% | 114.0% | 42.0% / 31.0% | −₹2,13,447 |

Findings: real at-the-money straddles fell from open to close on 68% of days. Opening prints were not inflated against model fair value. Stops on every-day strategies look good with ideal fills but fall apart once stop fills slip; the expiry-day straddle with a 50% stop held up best. Adding 1.5% wings at the same lot count lost money in most combinations, because buying the wings cost more than they saved. Unhedged short options have no limit on how much a day can lose.

## Which is most "evergreen"? (`evergreen.py`, Jan 2024 – Nov 2026, 35 full months)

| Strategy | Months up | Quarters up | Worst month | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|
| Strangle 1.5%, expiry days, no stop (real prices) | 89% | 91% | −1.7% | +8% | +2% | +8% |
| Straddle, expiry days, 50% per-leg stop (real prices) | 71% | 82% | −2.5% | +23% | +6% | +38% |
| Straddle, every day, no stop (real prices) | 77% | 91% | −14.6% | +36% | +82% | +84% |
| Delivery momentum + market filter | 43% | 55% | −7.4% | +47% | +7% | −6% |
| Nifty 50 buy and hold | 54% | 55% | −11.1% | +9% | +10% | −1% |

Time of day (real hourly Nifty): 09:15–10:15 is the most volatile hour (0.54% average range against about 0.30% from 11:15 to 14:15). In the calibrated simulation, selling the straddle at 10:15 rather than 09:15 gave a higher average and win rate; on non-expiry days, selling at 11:15 cut the worst day from −774 to −175 points.

Blend (rebalanced monthly): 50% momentum + 50% expiry straddle → 18.8% a year, 71% of months up, worst month −4.4%, every year positive.
