import os
import json
import pandas as pd
import yfinance as yf
from datetime import datetime
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient, ContentSettings

# Load credentials
load_dotenv()

TICKERS = {
    "Johnson & Johnson": "JNJ",
    "Pfizer": "PFE",
    "Novartis": "NVS",
    "Roche": "RHHBY",
    "Merck": "MRK",
    "AstraZeneca": "AZN"
}

def upload_json_to_blob(data_list, blob_name, local_path_to_delete):
    """Connects to Blob Service, uploads data, then cleans up local file."""
    try:
        connect_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
        container_name = os.getenv("AZURE_CONTAINER_NAME")

        blob_service_client = BlobServiceClient.from_connection_string(connect_str)
        blob_client = blob_service_client.get_blob_client(container=container_name, blob=blob_name)

        json_data = json.dumps(data_list, indent=4, ensure_ascii=False)

        print(f"Uploading to Blob Service: {blob_name}...")
        
        # 1. Upload
        blob_client.upload_blob(
            json_data, 
            overwrite=True, 
            content_settings=ContentSettings(content_type='application/json')
        )
        print("✅ Azure Blob Upload Successful.")

        # 2. Delete local file now that it's safe in the cloud
        if os.path.exists(local_path_to_delete):
            os.remove(local_path_to_delete)
            print(f"🗑️ Deleted local file: {local_path_to_delete}")

    except Exception as e:
        print(f"❌ Azure Blob Error (File not deleted): {e}")

# --- SCRAPE LOGIC ---
rows = []
print(f"Run started at: {datetime.now()}")

for company, ticker in TICKERS.items():
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="6mo", interval="1d", auto_adjust=True)
        if hist.empty or len(hist) < 2: continue

        close = hist["Close"]
        latest_close = float(close.iloc[-1])
        previous_close = float(close.iloc[-2])
        
        # Technical Logic
        ma20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else None
        ma50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
        
        if ma20 and ma50:
            signal = "BUY" if ma20 > ma50 else "SELL"
        else:
            signal = "HOLD"

        rows.append({
            "company": company,
            "ticker": ticker,
            "topic": "price",
            "date": hist.index[-1].strftime("%Y-%m-%d %H:%M:%S"),
            "current_price": round(latest_close, 4),
            "signal": signal,
            "ma20": round(ma20, 4) if ma20 else None,
            "ma50": round(ma50, 4) if ma50 else None
        })
    except Exception as e:
        print(f"Error scraping {ticker}: {e}")

# --- FINISH & UPLOAD ---
if rows:
    # 1. Save locally (for your 'backend/data/' folder)
    local_path = "backend/data/koerslijst_latest.json"
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    with open(local_path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=4, ensure_ascii=False)

    # 2. Upload to Blob Service
    # organize by folder 'prices/' and timestamp
    folder = "prices"
    filename = f"koerslijst_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
    upload_json_to_blob(rows, f"{folder}/{filename}", local_path)

print(f"Processed {len(rows)} companies. End time: {datetime.now()}")