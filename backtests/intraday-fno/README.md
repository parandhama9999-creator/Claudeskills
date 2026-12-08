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
