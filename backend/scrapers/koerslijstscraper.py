import os
import pandas as pd
import yfinance as yf
import psycopg2
from psycopg2.extras import Json
from datetime import datetime
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

# Load environment variables
load_dotenv()

# --- CONFIGURATION ---
TICKERS = {
    "Johnson & Johnson": "JNJ",
    "Pfizer": "PFE",
    "Novartis": "NVS",
    "Roche": "RHHBY",
    "Merck": "MRK",
    "AstraZeneca": "AZN"
}

# Load the local embedding model once at startup
model = SentenceTransformer('all-MiniLM-L6-v2')

def get_embedding(text):
    """Generates a 384-dimension vector."""
    return model.encode(text).tolist()

def connect_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        port=os.getenv("DB_PORT"),
        sslmode="require"
    )

def run_price_pipeline():
    print(f"🚀 Price Pipeline Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    rows = []
    
    for company, ticker in TICKERS.items():
        try:
            stock = yf.Ticker(ticker)
            # Fetch 6 months of daily data for accurate MA calculation
            hist = stock.history(period="6mo", interval="1d", auto_adjust=True)

            if hist.empty or len(hist) < 2:
                print(f"⚠️ No data for {ticker}")
                continue

            close = hist["Close"]
            latest_price = float(close.iloc[-1])
            prev_price = float(close.iloc[-2])
            
            # Technical Analysis
            ma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else None
            ma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
            
            if ma20 and ma50:
                signal = "BUY" if ma20 > ma50 else "SELL"
                reason = f"MA20 ({round(ma20, 2)}) is {'above' if ma20 > ma50 else 'below'} MA50 ({round(ma50, 2)})"
            else:
                signal = "HOLD"
                reason = "Insufficient data for MA crossover"

            # Create the data record
            # We use datetime.now() for the 'date' to track exactly when we scraped
            run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # This string is what the AI will "search" for later
            content = f"Stock update for {company} ({ticker}): Price is {round(latest_price, 2)}. Signal is {signal}. {reason}."
            
            rows.append({
                "company": company,
                "ticker": ticker,
                "topic": "price",
                "event_date": run_time,
                "content": content,
                "metadata": {
                    "current_price": round(latest_price, 4),
                    "previous_close": round(prev_price, 4),
                    "signal": signal,
                    "ma20": round(ma20, 4) if ma20 else None,
                    "ma50": round(ma50, 4) if ma50 else None
                }
            })
            print(f"✅ Processed {ticker}: {signal}")

        except Exception as e:
            print(f"❌ Error scraping {ticker}: {e}")

    # --- DATABASE UPLOAD ---
    if rows:
        try:
            conn = connect_db()
            cur = conn.cursor()
            
            for row in rows:
                # Generate embedding for the descriptive content string
                vector = get_embedding(row["content"])
                
                cur.execute("""
                    INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    row["company"],
                    row["ticker"],
                    row["topic"],
                    row["event_date"],
                    row["content"],
                    "https://finance.yahoo.com", # Default URL for prices
                    Json(row["metadata"]),
                    vector
                ))
            
            conn.commit()
            print(f"🏆 Successfully pushed {len(rows)} price updates to Database.")
            
        except Exception as e:
            print(f"❌ Database Error: {e}")
        finally:
            if 'cur' in locals(): cur.close()
            if 'conn' in locals(): conn.close()

if __name__ == "__main__":
    run_price_pipeline()