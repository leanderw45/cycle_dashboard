# Business Cycle Dashboard

One file, live FRED data, no API key. Data is downloaded on every launch.

```
pip install -r requirements.txt
streamlit run app.py
```

Opens at http://localhost:8501.

## How the phase is set

|  | Coincident > 0 | Coincident < 0 |
|---|---|---|
| **Leading > 0** | Expansion | Recovery |
| **Leading < 0** | Slowdown | Contraction |

Each score is the mean 6-month change of its series, scaled by each series' volatility and averaged over 3 months. The yield spread enters as a level. Lagging series, the Fed funds rate and liquidity are shown as confirmation and do not set the phase.

## Limits

Checked on quarterly FRED averages interpolated to months, 1996–2026: 25 of 28 recession months read Contraction, against 5 of 334 other months. Slowdown came 9 and 11 months before the 2001 and 2008 recessions, gave no useful warning in 2020, and also showed in 2022–25 without a recession. The test uses today's revised data and full-sample volatility, so real-time results would be worse.
