import os
import json
import requests
import pandas as pd
import yfinance as yf
import psycopg2
from psycopg2.extras import Json
from datetime import datetime
from newspaper import Article
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

# Load environment variables for DB and AI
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

# Load the local free embedding model
model = SentenceTransformer('all-MiniLM-L6-v2')

def get_embedding(text):
    """Generates a 384-dimension vector locally."""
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

# --- HEURISTIC ENGINE ---
def _recommendation_logic(title, text):
    negative_keywords = ["drop", "slides", "down", "fall", "lawsuit", "recall", "delay", "miss", "cut", "pulled", "fraud", "investigation", "warning", "decline", "loss", "default"]
    positive_keywords = ["rise", "up", "gain", "beats", "record", "strong", "surge", "approve", "win", "acquire", "expands", "growth", "upgrade", "buy", "revenue", "profit"]

    text_low = f"{title} {text}".lower()
    
    # Count occurrences to avoid "Single Word" errors
    neg_hits = [kw for kw in negative_keywords if kw in text_low]
    pos_hits = [kw for kw in positive_keywords if kw in text_low]

    if len(neg_hits) > len(pos_hits):
        return "Pull Out", f"Negative signals ({', '.join(neg_hits[:2])}) outweigh positive ones."
    elif len(pos_hits) > len(neg_hits):
        return "Invest", f"Positive signals ({', '.join(pos_hits[:2])}) suggest growth."
    else:
        return "Hold", "Mixed or neutral signals detected."

# --- SCRAPING HELPERS ---
def _get_url(item):
    if isinstance(item, dict):
        if "link" in item: return item.get("link")
        content = item.get("content") or {}
        if isinstance(content, dict):
            for key in ("clickThroughUrl", "canonicalUrl"):
                url_data = content.get(key)
                if isinstance(url_data, dict): return url_data.get("url")
    return None

# --- MAIN EXECUTION ---
seen_urls = set()
if os.path.exists("seen_urls.txt"):
    with open("seen_urls.txt", "r") as f:
        seen_urls = set(f.read().splitlines())

all_new_articles = []
print(f"Scraper Started: {datetime.now()}")

for company, ticker in TICKERS.items():
    print(f"Fetching news for {company}...")
    news_items = yf.Ticker(ticker).news

    for item in news_items:
        url = _get_url(item)
        if not url or url in seen_urls:
            continue

        try:
            # 1. Scraping
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            article = Article(r.url)
            article.download()
            article.parse()
            
            if not article.text.strip():
                continue

            # 2. Heuristics
            rec, reason = _recommendation_logic(article.title, article.text)
            
            # 3. Create Record
            article_data = {
                "company": company,
                "ticker": ticker,
                "topic": "news",
                "title": article.title,
                "text": article.text,
                "url": r.url,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "recommendation": rec,
                "reason": reason
            }
            all_new_articles.append(article_data)
            seen_urls.add(r.url)

        except Exception as e:
            print(f"Skipping {url} due to error: {e}")

# --- DB INGESTION & FILE SAVING ---
if all_new_articles:
    # Save to JSON for history
    with open("backend/data/pharma_news.json", "a+", encoding="utf-8") as f:
        json.dump(all_new_articles, f, indent=4, ensure_ascii=False)

    # Save to JSONL for Ollama Training
    with open("ollama_training_data.jsonl", "a", encoding="utf-8") as f:
        for art in all_new_articles:
            prompt = f"Company: {art['company']}\nTitle: {art['title']}\nArticle: {art['text'][:500]}...\nRecommendation:"
            completion = f"{art['recommendation']}\nReason: {art['reason']}"
            f.write(json.dumps({"prompt": prompt, "completion": completion}) + "\n")

    # UPLOAD TO AZURE PGVECTOR
    try:
        conn = connect_db()
        cur = conn.cursor()
        for art in all_new_articles:
            content_to_embed = f"{art['title']} {art['text'][:1000]}"
            vector = get_embedding(content_to_embed)
            
            cur.execute("""
                INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                art['company'], art['ticker'], "news", art['date'], 
                art['text'][:500], art['url'], 
                Json({"rec": art['recommendation'], "reason": art['reason']}), 
                vector
            ))
        conn.commit()
        print(f"Successfully uploaded {len(all_new_articles)} articles to Azure.")
    except Exception as e:
        print(f"Database upload failed: {e}")
    finally:
        if 'conn' in locals(): conn.close()

# Update seen URLs
with open("seen_urls.txt", "w") as f:
    f.write("\n".join(seen_urls))

print(f"Scraper Finished: {datetime.now()}")