import psycopg2
from psycopg2.extras import RealDictCursor
import os
import re
import sys
import nltk
from nltk.tokenize import word_tokenize
from rank_bm25 import BM25Okapi
from nltk.corpus import stopwords
from dotenv import load_dotenv
from semantic_vector_search import get_source_key

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

from utils.logger import setup_logger

logger = setup_logger("mira.keyword")

load_dotenv()


def ensure_nltk_resources():
    resources = [
        ("corpora/stopwords", "stopwords"),
        ("tokenizers/punkt", "punkt"),
        ("tokenizers/punkt_tab", "punkt_tab"),
    ]

    for resource_path, download_name in resources:
        try:
            nltk.data.find(resource_path)
        except LookupError:
            nltk.download(download_name)


ensure_nltk_resources()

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


def extract_companies(query):
    """
    Checkt of bedrijven uit de company map in de query voorkomen.
    Retourneert een lijst van gevonden (company, ticker) tuples.
    """
    found_entities = []

    for key, (company, ticker) in COMPANY_MAP.items():
        if key in query.lower():
            if (company, ticker) not in found_entities:
                found_entities.append((company, ticker))

    logger.info(
        f"Keyword entity extraction | query={query} | found_companies={found_entities}"
    )

    return found_entities


def tokenize(text):
    """
    Splitst tekst in tokens.
    Stopwoorden en tokens kleiner dan 2 karakters worden gefilterd.
    """
    if not text:
        return []

    text = text.lower().replace(",", ".")
    text = re.sub(r"[^a-z0-9.]", " ", text)
    stop_words = set(stopwords.words("english"))

    tokens = word_tokenize(text)
    filtered_tokens = [
        word for word in tokens
        if word not in stop_words and (len(word) > 1 or word.isdigit())
    ]
    return filtered_tokens


def get_content(company=None, ticker=None):
    """
    Haalt content uit de database.
    - Als ticker is gevonden: filter hard op ticker
    - Anders als company is gevonden: filter op company
    - Anders: pak de meest recente algemene data
    """
    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if ticker:
                sql = """
                    SELECT
                        id,
                        company,
                        ticker,
                        topic,
                        event_date,
                        content,
                        url,
                        metadata
                    FROM financial_insights
                    WHERE ticker = %s
                    ORDER BY event_date DESC
                """
                cur.execute(sql, (ticker,))

            elif company:
                sql = """
                    SELECT
                        id,
                        company,
                        ticker,
                        topic,
                        event_date,
                        content,
                        url,
                        metadata
                    FROM financial_insights
                    WHERE company = %s
                    ORDER BY event_date DESC
                """
                cur.execute(sql, (company,))

            else:
                sql = """
                    SELECT
                        id,
                        company,
                        ticker,
                        topic,
                        event_date,
                        content,
                        url,
                        metadata
                    FROM financial_insights
                    ORDER BY event_date DESC
                    LIMIT 500
                """
                cur.execute(sql)

            rows = cur.fetchall()

            logger.info(
                f"Keyword DB content loaded | company={company} | ticker={ticker} | rows_count={len(rows)}"
            )
    finally:
        conn.close()

    return rows


def keyword_search_candidates(query, rows, candidate_pool=15):
    """
    Geeft een ranked lijst terug van BM25 candidates.
    Deze lijst wordt later gebruikt in hybrid retrieval.
    """
    if not rows:
        logger.warning(f"Keyword search received no rows | query={query}")
        return []

    corpus_texts = [row["content"] or "" for row in rows]
    tokenized_corpus = [tokenize(doc) for doc in corpus_texts]

    bm25 = BM25Okapi(tokenized_corpus)
    tokenized_query = tokenize(query)

    candidates = bm25.get_top_n(
        tokenized_query,
        rows,
        n=min(candidate_pool, len(rows))
    )

    logger.info(
        f"BM25 candidates selected | query={query} | candidate_count={len(candidates)}"
    )

    for idx, row in enumerate(candidates[:5], start=1):
        logger.info(
            f"BM25 candidate {idx} | "
            f"id={row.get('id')} | "
            f"company={row.get('company')} | "
            f"ticker={row.get('ticker')} | "
            f"topic={row.get('topic')} | "
            f"url={row.get('url')}"
        )

    return candidates


def keyword_based_search(query, rows, top_k):
    """
    Zoekt de meest relevante bronnen op basis van BM25 keyword matching.
    Filtert dubbele resultaten en geeft top_k unieke resultaten terug.
    """
    logger.info(
        f"Keyword based search started | query={query} | input_rows={len(rows)} | top_k={top_k}"
    )

    candidates = keyword_search_candidates(query, rows, candidate_pool=15)

    used_ids = set()
    used_sources = set()

    selected = []
    for row in candidates:
        source_key = get_source_key(row)

        if row["id"] in used_ids:
            continue
        if source_key in used_sources:
            continue

        selected.append(row)
        used_ids.add(row["id"])
        used_sources.add(source_key)

        if len(selected) >= top_k:
            break

    if len(selected) < top_k:
        for row in candidates:
            if row["id"] not in used_ids:
                selected.append(row)
                used_ids.add(row["id"])
            if len(selected) >= top_k:
                break

    logger.info(
        f"Keyword based search completed | query={query} | selected_count={len(selected)}"
    )

    for idx, row in enumerate(selected, start=1):
        logger.info(
            f"Keyword selected result {idx} | "
            f"id={row.get('id')} | "
            f"company={row.get('company')} | "
            f"ticker={row.get('ticker')} | "
            f"topic={row.get('topic')} | "
            f"url={row.get('url')}"
        )

    return selected


if __name__ == "__main__":
    query = "Should I invest in Pfizer considering their revenue trends and dividend sustainability?"
    # query = "What are the general market trends?"

    found_companies = extract_companies(query)

    company = found_companies[0][0] if found_companies else None
    ticker = found_companies[0][1] if found_companies else None

    rows = get_content(company = company, ticker = ticker)

    if not rows:
        print("No data found in database.")

    results = keyword_based_search(query, rows, top_k=3)

    detected_companies = [c[0] for c in found_companies] if found_companies else "None"
    print(f"\nDetected companies: {detected_companies}")
    print(f"Found results ({len(results)}):")

    for i, res in enumerate(results, start=1):
        print(f"\nResult {i}:")
        print(f"Company: {res['company']} ({res['ticker']})")
        print(f"URL: {res['url']}")
        advies = res.get("metadata", {}).get("recommendation", "No recommendation")
        print(f"Analyst advice: {advies}")
        print(f"Content: {res['content'][:200]}...")