import os
import json
import requests
import yfinance as yf
from datetime import datetime
from newspaper import Article
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient, ContentSettings

# Load credentials
load_dotenv()

# --- CONFIGURATION ---
TICKERS = {
    "Johnson & Johnson": "JNJ", "Pfizer": "PFE", "Novartis": "NVS",
    "Roche": "RHHBY", "Merck": "MRK", "AstraZeneca": "AZN"
}

CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
CONTAINER_NAME = os.getenv("AZURE_CONTAINER_NAME")
SEEN_URLS_BLOB = "config/seen_urls.txt"

# --- CLOUD STATE HELPERS ---
def get_seen_urls_from_blob():
    try:
        service_client = BlobServiceClient.from_connection_string(CONNECTION_STRING)
        blob_client = service_client.get_blob_client(container=CONTAINER_NAME, blob=SEEN_URLS_BLOB)
        if blob_client.exists():
            data = blob_client.download_blob().readall().decode('utf-8')
            return set(data.splitlines())
    except Exception as e:
        print(f"⚠️ State Warning: {e}")
    return set()

def save_seen_urls_to_blob(url_set):
    try:
        service_client = BlobServiceClient.from_connection_string(CONNECTION_STRING)
        blob_client = service_client.get_blob_client(container=CONTAINER_NAME, blob=SEEN_URLS_BLOB)
        blob_client.upload_blob("\n".join(url_set), overwrite=True)
        print(f"✅ State Synced: {len(url_set)} URLs in cloud.")
    except Exception as e:
        print(f"❌ State Sync Failed: {e}")

def upload_news_to_blob(data_list, blob_name):
    try:
        service_client = BlobServiceClient.from_connection_string(CONNECTION_STRING)
        blob_client = service_client.get_blob_client(container=CONTAINER_NAME, blob=blob_name)
        json_data = json.dumps(data_list, indent=4, ensure_ascii=False)
        blob_client.upload_blob(json_data, overwrite=True, content_settings=ContentSettings(content_type='application/json'))
        print(f"✅ News Batch Uploaded to Blob: {blob_name}")
    except Exception as e:
        print(f"❌ Blob Upload Failed: {e}")

# --- SCRAPER LOGIC ---
def _recommendation_logic(title, text):
    neg = ["drop", "slides", "down", "fall", "lawsuit", "recall", "delay", "miss", "fraud"]
    pos = ["rise", "up", "gain", "beats", "record", "strong", "surge", "approve", "win"]
    text_low = f"{title} {text}".lower()
    neg_hits = [k for k in neg if k in text_low]
    pos_hits = [k for k in pos if k in text_low]
    if len(neg_hits) > len(pos_hits): return "Pull Out", f"Negative hits: {', '.join(neg_hits[:2])}"
    if len(pos_hits) > len(neg_hits): return "Invest", f"Positive hits: {', '.join(pos_hits[:2])}"
    return "Hold", "Neutral signals."

def _get_url(item):
    if isinstance(item, dict):
        if "link" in item: return item.get("link")
        content = item.get("content") or {}
        for key in ("clickThroughUrl", "canonicalUrl"):
            u = content.get(key)
            if isinstance(u, dict): return u.get("url")
    return None

def chunk_text(text, chunk_size=1000, chunk_overlap=200):
    """
    Splits text into smaller pieces with overlap.
    chunk_size: approximate characters per chunk.
    chunk_overlap: how many characters to repeat from the previous chunk.
    """
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk.strip())
        start += (chunk_size - chunk_overlap)
    return chunks

# --- MAIN ---
if __name__ == "__main__":
    seen_urls = get_seen_urls_from_blob()
    all_new_articles = []
    
    session = requests.Session()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    print(f"Scraper Started: {datetime.now()}")

    for company, ticker in TICKERS.items():
        print(f"Checking {ticker}...")
        try:
            news = yf.Ticker(ticker).news
            for item in news:
                url = _get_url(item)
                if not url or url in seen_urls: continue

                try:
                    resp = session.get(url, headers=headers, timeout=10)
                    if resp.status_code != 200: continue
                    
                    article = Article(url)
                    article.set_html(resp.text)
                    article.parse()
                    
                    if not article.text.strip(): continue

                    rec, reason = _recommendation_logic(article.title, article.text)
                    
                    text_chunks = chunk_text(article.text)

                    all_new_articles.append({
                        "company": company,
                        "ticker": ticker,
                        "topic": "news",
                        "title": article.title,
                        "chunks": text_chunks,
                        "url": url,
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "recommendation": rec,
                        "reason": reason
                    })
                    seen_urls.add(url)
                except: continue
        except Exception as e:
            print(f"Error {ticker}: {e}")

    if all_new_articles:
        # Step 1: Upload JSON batch to Blob
        batch_name = f"news/batch_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
        upload_news_to_blob(all_new_articles, batch_name)

        # Step 2: Sync seen URLs so we don't repeat
        save_seen_urls_to_blob(seen_urls)
    else:
        print("No new news found to upload.")
    
    print("Scraper Finished.")