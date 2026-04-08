# BM25
# User prompt kijkt naar BM25 index.
# Retrieved chunks worden samengevoegd, deduplicated and ranked.
# Reciprocal rank fusion op de beste resultaten van keyword en semantic te krijgen
# In metadata staat ook een advies. Gebruiken?

import psycopg2
from psycopg2.extras import RealDictCursor
import os
from nltk.tokenize import word_tokenize
from rank_bm25 import BM25Okapi
from nltk.corpus import stopwords
from dotenv import load_dotenv


load_dotenv()


COMPANY_MAP = {
    "johnson & johnson": ("Johnson & Johnson", "JNJ"),
    "jnj": ("Johnson & Johnson", "JNJ"),

    "pfizer": ("Pfizer", "PFE"),
    "pfe": ("Pfizer", "PFE"),

    "novartis": ("Novartis", "NVS"),
    "nvs": ("Novartis", "NVS"),

    "roche": ("Roche", "RHHBY"),
    "rhhby": ("Roche", "RHHBY"),

    "merck": ("Merck", "MRK"),
    "mrk": ("Merck", "MRK"),

    "astrazeneca": ("AstraZeneca", "AZN"),
    "azn": ("AstraZeneca", "AZN"),
}


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        port=os.getenv("DB_PORT"),
        sslmode="require"
    )

def tokenize(text):
    stop_words = set(stopwords.words('dutch'))
    tokens = word_tokenize(text)
    filtered_tokens = [word for word in tokens if
                       word.lower() not in stop_words]
    return filtered_tokens


def get_content(company=None, ticker=None):
    conn = get_connection()
    sql = "SELECT id, company, ticker, topic, event_date, content, url, metadata FROM financial_insights"
    params = []

    if company:
        sql += " WHERE company = %s"
        params.append(company)

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        return []


    # Onderstaande misschien gebruiken?
    # print(f"Building BM25 index with {len(chunk_texts)} chunks")
    # tokenized_corpus = [tokenize(doc) for doc in chunk_texts]
    #
    # # Filter out empty documents
    # non_empty_corpus = []
    # non_empty_ids = []
    # non_empty_texts = []
    # for tokens, chunk_id, chunk_text in zip(tokenized_corpus, chunk_ids,
    #                                         chunk_texts):
    #     if tokens:  # Only include non-empty token lists
    #         non_empty_corpus.append(tokens)
    #         non_empty_ids.append(chunk_id)
    #         non_empty_texts.append(chunk_text)
    #
    # if not non_empty_corpus:
    #     print("WARNING: All documents are empty after tokenization!")
    #     return BM25Okapi([["dummy"]]), [], []
    #
    # bm25 = BM25Okapi(non_empty_corpus)
    # return bm25, non_empty_ids, non_empty_texts

    # fallback idee voor als er geen data is:
    # if not data:
    #     print("WARNING: No chunks found in database!")
    #     print("Creating empty BM25 index...")
    #     # Return empty structures to avoid crash
    #     return BM25Okapi([["dummy"]]), [], []
    pass


#     doc_scores = bm25.get_scores(tokenized_query)
#     print(doc_scores)
#
#     top_doc = bm25.get_top_n(tokenized_query, content, n=1)


def main():
    query = "Is het verstandig om te investeren in Pfizer?"
    tokenize(query)
    get_content(company="Pfizer", ticker="PFE")

main()