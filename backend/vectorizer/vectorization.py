import os
import json
import psycopg2
from psycopg2.extras import Json
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
import re

load_dotenv()

# Load the local free model
model = SentenceTransformer('all-MiniLM-L6-v2')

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

def process_and_insert(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data_list = json.load(f)
        
        print(f"Loaded {len(data_list) if isinstance(data_list, list) else 1} items from JSON.")

        conn = connect_db()
        cur = conn.cursor()
        print("Connected to Azure Database successfully.")

        items = data_list if isinstance(data_list, list) else [data_list]

        COMPANY_TICKER_MAP = {
            "Johnson & Johnson": "JNJ",
            "Pfizer": "PFE",
            "Novartis": "NVS",
            "Roche": "RHHBY",
            "Merck": "MRK",
            "AstraZeneca": "AZN"
        }

        for index, item in enumerate(items):
            company = item.get("company", "Unknown")
            topic = item.get("topic", "unknown")
            ticker = item.get("ticker")
            if not ticker or ticker == "N/A":
                ticker = COMPANY_TICKER_MAP.get(company, "N/A")
            date = item.get("date")
            url = item.get("url", "")
            
            print(f"  Attempting to insert item {index+1}: {company}...")

            # 1. GENERATE THE TEXT TO VECTORIZE
            if topic == "price":
                ma20 = item.get("ma20")
                ma50 = item.get("ma50")
                signal = item.get("signal", "HOLD")
                
                # Create a descriptive "Reason" string for the vectorizer
                if ma20 and ma50:
                    reason = f"MA20 ({ma20}) is {'above' if ma20 > ma50 else 'below'} MA50 ({ma50})."
                else:
                    reason = "Insufficient moving average data for technical analysis."
                    
                # This is what gets vectorized
                content = f"Stock update for {company} ({ticker}): Signal is {signal}. Reason: {reason}"
                
            elif topic == "news":
                content = f"{item.get('title', '')} {item.get('text', '')}"

            # 2. GENERATE EMBEDDING
            embedding = get_embedding(content)
            
            # 3. PREPARE METADATA
            metadata = {k: v for k, v in item.items() if k not in ["company", "ticker", "topic", "date", "url"]}

            # 4. THE MISSING SQL CALL
            cur.execute("""
                INSERT INTO financial_insights (company, ticker, topic, event_date, content, url, metadata, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                company, 
                ticker, 
                topic, 
                date, 
                content[:1000], # Store a snippet/text
                url, 
                Json(metadata), 
                embedding
            ))
            
        # COMMIT AFTER THE LOOP (OR INSIDE IF YOU PREFER)
        conn.commit()
        print(f"SUCCESS: Committed {len(items)} changes to Database for {file_path}")
        
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        if 'conn' in locals(): conn.rollback() # Rollback if something goes wrong
    finally:
        if 'cur' in locals(): cur.close()
        if 'conn' in locals(): conn.close()

def process_training_jsonl(file_path):
    conn = connect_db()
    cur = conn.cursor()
    COMPANY_TICKER_MAP = {
            "Johnson & Johnson": "JNJ",
            "Pfizer": "PFE",
            "Novartis": "NVS",
            "Roche": "RHHBY",
            "Merck": "MRK",
            "AstraZeneca": "AZN"
        }
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            item = json.loads(line)
            prompt = item.get("prompt", "")
            completion = item.get("completion", "")
            
            # Extract Recommendation and Reason from completion string
            # Format: "Pull Out\nReason: Detected negative signal 'down'..."
            lines = completion.split('\n')
            rec_label = lines[0] if len(lines) > 0 else "Unknown"
            reason_text = lines[1].replace("Reason: ", "") if len(lines) > 1 else ""

            # Extract Company name for the Ticker Map
            company_match = re.search(r"Company: (.*)\n", prompt)
            company = company_match.group(1) if company_match else "Unknown"
            ticker = COMPANY_TICKER_MAP.get(company, "N/A")

            # Vectorize the Prompt (the context)
            embedding = get_embedding(prompt)

            cur.execute("""
                INSERT INTO financial_insights (company, ticker, topic, content, metadata, embedding)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                company, 
                ticker, 
                "training_sample", 
                prompt[:1000], 
                Json({
                    "heuristic_recommendation": rec_label,
                    "heuristic_reason": reason_text,
                    "full_completion": completion
                }), 
                embedding
            ))
    conn.commit()
    # ... close connections
    if 'cur' in locals(): cur.close()
    if 'conn' in locals(): conn.close()

# Run for all files in your data folder
if __name__ == "__main__":
    # Based on your folder image, 'vectorizer' and 'data' are both inside 'backend'
    # If running from inside 'vectorizer', the path to data is '../data'
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    files = ["koerslijst_latest.json", "pharma_news.json"] 
    
    print(f"Checking for data in: {os.path.abspath(data_dir)}")
    
    for file in files:
        full_path = os.path.join(data_dir, file)
        if os.path.exists(full_path):
            print(f"--- Processing {file} ---")
            process_and_insert(full_path)
        else:
            print(f"--- Error: File not found at {full_path} ---")
    # Process training data    
    training_file = os.path.join(data_dir, "ollama_training_data.jsonl")
    if os.path.exists(training_file):
        print(f"--- Processing Training Data ---")
        process_training_jsonl(training_file)