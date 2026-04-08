import os
import json
import psycopg2
import re
from psycopg2.extras import Json
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient

load_dotenv()

# Load the local free model
model = SentenceTransformer('all-MiniLM-L6-v2')

COMPANY_TICKER_MAP = {
    "Johnson & Johnson": "JNJ", "Pfizer": "PFE", "Novartis": "NVS",
    "Roche": "RHHBY", "Merck": "MRK", "AstraZeneca": "AZN"
}

def get_embedding(text):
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

def process_blob_content(content_str, blob_name):
    """Parses JSON content and inserts into DB with Chunking for News."""
    conn = connect_db()
    cur = conn.cursor()
    
    try:
        # 1. DATA LOADING
        if blob_name.endswith(".jsonl"):
            items = [json.loads(line) for line in content_str.strip().split('\n')]
            topic_override = "training_sample"
        else:
            data = json.loads(content_str)
            items = data if isinstance(data, list) else [data]
            topic_override = None

        total_inserted = 0

        # 2. PROCESSING LOOP
        for item in items:
            topic = topic_override or item.get("topic", "unknown")
            company = item.get("company", "Unknown")
            ticker = item.get("ticker") or COMPANY_TICKER_MAP.get(company, "N/A")
            date = item.get("date")
            url = item.get("url", "")

            # --- NEWS LOGIC (WITH CHUNKING) ---
            if topic == "news":
                chunks = item.get("chunks", [])
                title = item.get("title", "Untitled News")
                
                # If for some reason chunks are missing, fall back to full text
                if not chunks and item.get("text"):
                    chunks = [item.get("text")]

                for i, chunk_content in enumerate(chunks):
                    # We add context (Title) to every chunk so the vector is more accurate
                    text_to_embed = f"Title: {title} | Content: {chunk_content}"
                    embedding = get_embedding(text_to_embed)
                    
                    metadata = {
                        "chunk_index": i,
                        "total_chunks": len(chunks),
                        "recommendation": item.get("recommendation"),
                        "reason": item.get("reason"),
                        "title": title
                    }

                    cur.execute("""
                        INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (company, ticker, topic, date, chunk_content[:1000], url, Json(metadata), embedding))
                    total_inserted += 1

            # --- TRAINING DATA LOGIC ---
            elif topic == "training_sample":
                prompt = item.get("prompt", "")
                completion = item.get("completion", "")
                
                match = re.search(r"Company: (.*)\n", prompt)
                if match: company = match.group(1)

                embedding = get_embedding(prompt[:2000])
                metadata = {
                    "heuristic_recommendation": completion.split('\n')[0] if completion else "Unknown",
                    "full_completion": completion
                }

                cur.execute("""
                    INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (company, ticker, topic, date, prompt[:1000], url, Json(metadata), embedding))
                total_inserted += 1

            # --- PRICE DATA LOGIC (Fallback if Price is ever in Blobs) ---
            elif topic == "price":
                content = f"Stock update for {company} ({ticker}): Signal {item.get('signal')}"
                embedding = get_embedding(content)
                metadata = {k: v for k, v in item.items() if k not in ["company", "ticker", "topic", "date", "url"]}

                cur.execute("""
                    INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (company, ticker, topic, date, content, url, Json(metadata), embedding))
                total_inserted += 1

        conn.commit()
        print(f"✅ Processed {blob_name}: Inserted {total_inserted} total rows (including chunks).")
        return True

    except Exception as e:
        print(f"❌ Error processing {blob_name}: {e}")
        conn.rollback()
        return False
    finally:
        cur.close()
        conn.close()

def sync_blobs_to_db():
    connect_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    container_name = os.getenv("AZURE_CONTAINER_NAME")
    
    service_client = BlobServiceClient.from_connection_string(connect_str)
    container_client = service_client.get_container_client(container_name)

    print("Checking for new blobs...")
    blobs = container_client.list_blobs()
    
    count = 0
    for blob in blobs:
        # Ignore the config file
        if "config/" in blob.name:
            continue

        blob_client = container_client.get_blob_client(blob.name)
        content = blob_client.download_blob().readall().decode('utf-8')
        
        if process_blob_content(content, blob.name):
            blob_client.delete_blob()
            print(f"🗑️ Deleted processed blob: {blob.name}")
            count += 1

    print(f"Sync complete. {count} files removed from storage.")

if __name__ == "__main__":
    sync_blobs_to_db()