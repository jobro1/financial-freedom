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
    """Parses JSON content and inserts into DB based on topic."""
    conn = connect_db()
    cur = conn.cursor()
    
    try:
        # Detect if it's JSONL (Training) or standard JSON (Price/News)
        if blob_name.endswith(".jsonl"):
            items = [json.loads(line) for line in content_str.strip().split('\n')]
            topic_override = "training_sample"
        else:
            data = json.loads(content_str)
            items = data if isinstance(data, list) else [data]
            topic_override = None

        for item in items:
            topic = topic_override or item.get("topic", "unknown")
            company = item.get("company", "Unknown")
            ticker = item.get("ticker") or COMPANY_TICKER_MAP.get(company, "N/A")
            date = item.get("date")
            url = item.get("url", "")

            # Logic for Price Data
            if topic == "price":
                ma20, ma50 = item.get("ma20"), item.get("ma50")
                signal = item.get("signal", "HOLD")
                reason = f"MA20 ({ma20}) vs MA50 ({ma50})" if ma20 and ma50 else "Insufficient data"
                content = f"Stock update for {company} ({ticker}): Signal {signal}. {reason}"
                metadata = {k: v for k, v in item.items() if k not in ["company", "ticker", "topic", "date", "url"]}

            # Logic for News Data
            elif topic == "news":
                content = f"{item.get('title', '')} {item.get('text', '')}"
                metadata = {"rec": item.get("recommendation"), "reason": item.get("reason")}

            # Logic for Training Data (JSONL style)
            elif topic == "training_sample":
                prompt = item.get("prompt", "")
                completion = item.get("completion", "")
                content = prompt
                # Extract meta from the completion string
                lines = completion.split('\n')
                metadata = {
                    "heuristic_recommendation": lines[0] if len(lines) > 0 else "Unknown",
                    "full_completion": completion
                }
                # Regex to find company in training prompt
                match = re.search(r"Company: (.*)\n", prompt)
                if match: company = match.group(1)

            embedding = get_embedding(content[:2000]) # Cap text for embedding performance

            cur.execute("""
                INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (company, ticker, topic, date, content[:1000], url, Json(metadata), embedding))

        conn.commit()
        print(f"✅ Successfully processed {len(items)} items from {blob_name}")
        return True
    except Exception as e:
        print(f"❌ Error processing {blob_name}: {e}")
        conn.rollback()
        return False
    finally:
        cur.close()
        conn.close()

def sync_blobs_to_db():
    """Checks Azure Blob Storage for new files, processes them, then deletes them."""
    connect_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    container_name = os.getenv("AZURE_CONTAINER_NAME")
    
    service_client = BlobServiceClient.from_connection_string(connect_str)
    container_client = service_client.get_container_client(container_name)

    print("Checking for new blobs...")
    blobs = container_client.list_blobs()
    
    count = 0
    for blob in blobs:
        # Download blob content
        blob_client = container_client.get_blob_client(blob.name)
        content = blob_client.download_blob().readall().decode('utf-8')
        
        # Process into DB
        success = process_blob_content(content, blob.name)
        
        if success:
            # Delete from blob storage so we don't process it again next time
            blob_client.delete_blob()
            print(f"🗑️ Deleted blob from storage: {blob.name}")
            count += 1

    print(f"Sync complete. Processed {count} files.")

if __name__ == "__main__":
    sync_blobs_to_db()