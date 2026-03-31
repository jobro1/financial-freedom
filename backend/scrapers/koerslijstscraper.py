from datetime import datetime
import os
import pandas as pd
import yfinance as yf
import json

tickers = {
    "Johnson & Johnson": "JNJ",
    "Pfizer": "PFE",
    "Novartis": "NVS",
    "Roche": "RHHBY",
    "Merck": "MRK",
    "AstraZeneca": "AZN"
}

rows = []

print("Start time:", datetime.now().strftime("%m/%d/%Y %H:%M:%S"))

for company, ticker in tickers.items():
    print("Scraping koersdata voor:", company)

    try:
        stock = yf.Ticker(ticker)

        hist = stock.history(period="6mo", interval="1d", auto_adjust=True)

        if hist.empty or len(hist) < 2:
            print(f"Geen bruikbare koersdata voor {ticker}")
            continue

        close = hist["Close"]
        volume = hist["Volume"]

        latest_close = float(close.iloc[-1])
        previous_close = float(close.iloc[-2])
        latest_volume = int(volume.iloc[-1])

        change = latest_close - previous_close
        change_pct = (change / previous_close) * 100 if previous_close != 0 else 0

        ma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else None
        ma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None

        if ma20 is not None and ma50 is not None:
            if ma20 > ma50:
                signal = "BUY"
            elif ma20 < ma50:
                signal = "SELL"
            else:
                signal = "HOLD"
        else:
            signal = "HOLD"

        rows.append({
            "company": company,
            "ticker": ticker,
            "topic": "price",
            "date": hist.index[-1].strftime("%Y-%m-%d"),
            "current_price": round(latest_close, 4),
            "previous_close": round(previous_close, 4),
            "change": round(change, 4),
            "change_pct": round(change_pct, 2),
            "volume": latest_volume,
            "ma20": round(ma20, 4) if ma20 is not None else "",
            "ma50": round(ma50, 4) if ma50 is not None else "",
            "signal": signal
        })

    except Exception as e:
        print(f"Fout bij {ticker}: {e}")
        continue

df = pd.DataFrame(rows)

if not df.empty:
    data = df.to_dict('records')
    
    # Save latest
    with open("backend/data/koerslijst_latest.json", 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    
    # Append to history
    json_path = "backend/data/koerslijst_history.json"
    if os.path.exists(json_path):
        with open(json_path, 'r', encoding='utf-8') as f:
            existing = json.load(f)
        existing.extend(data)
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(existing, f, indent=4, ensure_ascii=False)
    else:
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

print("Aantal records:", len(df))
print(df)
print("End time:", datetime.now().strftime("%m/%d/%Y %H:%M:%S"))