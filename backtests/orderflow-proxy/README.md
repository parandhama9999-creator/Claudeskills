# Order-flow PROXY strategies, Nifty 100 stocks, hourly bars, Dec 2023 – Dec 2026

True order flow (bid/ask volume per price, footprint or cluster charts) is not freely available for NSE, so these use proxies: VWAP from hourly bars, "estimated delta" = where a bar closes in its range × its volume, and a volume profile with each bar's volume spread across its range. The 09:15 bar's missing Yahoo volume is filled as daily volume minus the other bars. Intraday MIS, ₹5 lakh, 1% risk per trade, at most 3 trades a day, flat by 15:15, Zerodha charges + 0.05% slippage per side.

| Strategy | 3 yrs per year / worst fall | Unseen year | Before costs (3 yrs) | After costs (3 yrs) |
|---|---|---|---|---|
| Absorption at yesterday's high/low | −6.0% / 19.8% | −7.6% | +₹62,544 | −₹83,813 |
| VWAP pullback + estimated delta | −30.4% / 69.6% | −36.3% | +₹1,11,684 | −₹3,29,100 |
| Opening range + volume | −30.3% / 69.3% | −30.7% | +₹57,586 | −₹3,28,385 |
| Value area 80% rule | −38.4% / 76.4% | −36.5% | −₹1,68,444 | −₹3,80,855 |

Every setting of every strategy lost money after costs, in every full year. Three had a tiny edge before costs (+0.01 to +0.05 R per trade), far smaller than the charges and slippage (about 0.15–0.2 R per trade). Testing real footprint or cluster signals needs bid/ask tick data from a paid vendor.
